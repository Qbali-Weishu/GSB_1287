#!/usr/bin/env python3
"""
元数据清理工具 - 递归扫描并清除Office文档、PDF和图片中的隐私元数据
"""

import os
import sys
import argparse
import logging
import shutil
from datetime import datetime
from typing import List, Tuple, Optional, Dict, Any

from core.office_cleaner import OfficeCleaner
from core.pdf_cleaner import PDFCleaner
from core.image_cleaner import ImageCleaner


logger = logging.getLogger(__name__)


class MetadataCleaner:
    """元数据清理器主类"""
    
    SUPPORTED_EXTENSIONS = {
        '.docx': 'office',
        '.xlsx': 'office',
        '.pdf': 'pdf',
        '.jpg': 'image',
        '.jpeg': 'image'
    }
    
    DEFAULT_MAX_BACKUP_COUNT = 10
    
    def __init__(self, recursive: bool = True, backup: bool = True, 
                 backup_dir: str = None, max_backup_count: int = DEFAULT_MAX_BACKUP_COUNT):
        """
        初始化元数据清理器
        
        Args:
            recursive: 是否递归扫描子目录
            backup: 是否在清理前备份文件
            backup_dir: 备份文件存放目录（可选，默认在原文件同目录）
            max_backup_count: 最大备份文件数量（超过后删除最旧的）
        """
        self.recursive = recursive
        self.backup = backup
        self.backup_dir = backup_dir
        self.max_backup_count = max_backup_count
        
    def scan_directory(self, directory: str) -> List[Tuple[str, str]]:
        """
        扫描目录，查找支持的文件类型
        
        Args:
            directory: 要扫描的目录路径
            
        Returns:
            列表，包含(文件路径, 文件类型)的元组
        """
        if not os.path.isdir(directory):
            raise ValueError(f"目录不存在: {directory}")
        
        supported_files = []
        
        if self.recursive:
            for root, dirs, files in os.walk(directory):
                for filename in files:
                    file_path = os.path.join(root, filename)
                    file_type = self._get_file_type(filename)
                    if file_type:
                        supported_files.append((file_path, file_type))
        else:
            for filename in os.listdir(directory):
                file_path = os.path.join(directory, filename)
                if os.path.isfile(file_path):
                    file_type = self._get_file_type(filename)
                    if file_type:
                        supported_files.append((file_path, file_type))
        
        return supported_files
    
    def _get_file_type(self, filename: str) -> Optional[str]:
        """
        根据文件扩展名确定文件类型
        
        Args:
            filename: 文件名
            
        Returns:
            文件类型，如果不支持则返回None
        """
        ext = os.path.splitext(filename)[1].lower()
        return self.SUPPORTED_EXTENSIONS.get(ext)
    
    def _format_size(self, size: int) -> str:
        """
        格式化文件大小
        
        Args:
            size: 字节数
            
        Returns:
            格式化的字符串
        """
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size < 1024.0:
                return f"{size:.1f} {unit}"
            size /= 1024.0
        return f"{size:.1f} TB"
    
    def _format_size_diff(self, diff: int) -> str:
        """
        格式化大小差异
        
        Args:
            diff: 大小差异（字节）
            
        Returns:
            格式化的字符串
        """
        if diff > 0:
            return f"+{self._format_size(diff)}"
        elif diff < 0:
            return f"-{self._format_size(-diff)}"
        else:
            return "0 B"
    
    def clean_file(self, file_path: str, file_type: str) -> Dict[str, Any]:
        """
        清理单个文件的元数据
        
        Args:
            file_path: 文件路径
            file_type: 文件类型
            
        Returns:
            包含清理结果的字典
        """
        result = {
            'file_path': file_path,
            'file_type': file_type,
            'success': False,
            'backup_path': None,
            'cleaned_fields': [],
            'removed_gps': False,
            'removed_xmp': False,
            'removed_custom_xml': False,
            'removed_thumbnail': False,
            'removed_content_types_entries': 0,
            'error': None,
            'original_size': 0,
            'cleaned_size': 0,
            'size_diff': 0
        }
        
        if not os.path.isfile(file_path):
            result['error'] = f"文件不存在: {file_path}"
            logger.error(result['error'])
            return result
        
        try:
            original_size = os.path.getsize(file_path)
            result['original_size'] = original_size
            
            if self.backup:
                backup_path = self._create_backup(file_path)
                result['backup_path'] = backup_path
            
            cleaner = self._get_cleaner(file_type)
            if cleaner:
                clean_result = cleaner.clean(file_path)
                
                if isinstance(clean_result, dict):
                    result['success'] = clean_result.get('success', False)
                    result['cleaned_fields'] = clean_result.get('cleaned_fields', [])
                    result['removed_gps'] = clean_result.get('removed_gps', False)
                    result['removed_xmp'] = clean_result.get('removed_xmp', False)
                    result['removed_custom_xml'] = clean_result.get('removed_custom_xml', False)
                    result['removed_thumbnail'] = clean_result.get('removed_thumbnail', False)
                    result['removed_content_types_entries'] = clean_result.get('removed_content_types_entries', 0)
                    result['error'] = clean_result.get('error')
                    
                    if 'original_size' in clean_result and 'cleaned_size' in clean_result:
                        result['original_size'] = clean_result['original_size']
                        result['cleaned_size'] = clean_result['cleaned_size']
                    elif os.path.exists(file_path):
                        result['cleaned_size'] = os.path.getsize(file_path)
                    
                    if result['cleaned_size'] > 0:
                        result['size_diff'] = result['cleaned_size'] - result['original_size']
                else:
                    result['success'] = clean_result
                    if os.path.exists(file_path):
                        result['cleaned_size'] = os.path.getsize(file_path)
                        result['size_diff'] = result['cleaned_size'] - result['original_size']
                
                if result['success']:
                    logger.info(f"成功清理元数据: {file_path}")
                    if result['size_diff'] != 0:
                        size_diff_str = self._format_size_diff(result['size_diff'])
                        original_str = self._format_size(result['original_size'])
                        cleaned_str = self._format_size(result['cleaned_size'])
                        logger.info(f"  文件大小: {original_str} → {cleaned_str} ({size_diff_str})")
                else:
                    logger.error(f"清理失败: {file_path}")
                    if result['error']:
                        logger.error(f"  错误: {result['error']}")
                
                return result
            else:
                result['error'] = f"不支持的文件类型: {file_type}"
                logger.error(result['error'])
                return result
                
        except Exception as e:
            result['error'] = f"清理文件时出错: {str(e)}"
            logger.exception(result['error'])
            return result
    
    def _get_cleaner(self, file_type: str):
        """
        根据文件类型获取对应的清理器
        
        Args:
            file_type: 文件类型
            
        Returns:
            对应的清理器实例
        """
        if file_type == 'office':
            return OfficeCleaner()
        elif file_type == 'pdf':
            return PDFCleaner()
        elif file_type == 'image':
            return ImageCleaner()
        return None
    
    def _generate_backup_name(self, file_path: str) -> str:
        """
        生成带时间戳的备份文件名
        
        Args:
            file_path: 原始文件路径
            
        Returns:
            备份文件路径
        """
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = os.path.basename(file_path)
        
        if self.backup_dir:
            if not os.path.exists(self.backup_dir):
                try:
                    os.makedirs(self.backup_dir, exist_ok=True)
                except Exception as e:
                    logger.error(f"创建备份目录失败: {str(e)}")
                    raise
            
            backup_path = os.path.join(self.backup_dir, f"{filename}.{timestamp}.bak")
        else:
            backup_path = f"{file_path}.{timestamp}.bak"
        
        counter = 1
        original_backup_path = backup_path
        while os.path.exists(backup_path):
            backup_path = f"{original_backup_path}.{counter}"
            counter += 1
        
        return backup_path
    
    def _get_existing_backups(self, file_path: str) -> List[str]:
        """
        获取指定文件的所有现有备份文件
        
        Args:
            file_path: 原始文件路径
            
        Returns:
            备份文件路径列表（按时间排序，最旧的在前）
        """
        filename = os.path.basename(file_path)
        backups = []
        
        if self.backup_dir:
            search_dir = self.backup_dir
            prefix = f"{filename}."
        else:
            search_dir = os.path.dirname(file_path)
            if not search_dir:
                search_dir = '.'
            prefix = f"{filename}."
        
        if not os.path.exists(search_dir):
            return backups
        
        try:
            for name in os.listdir(search_dir):
                if name.startswith(prefix) and name.endswith('.bak'):
                    full_path = os.path.join(search_dir, name)
                    if os.path.isfile(full_path):
                        backups.append(full_path)
        except Exception as e:
            logger.warning(f"获取现有备份列表时出错: {str(e)}")
        
        backups.sort(key=lambda x: os.path.getmtime(x))
        
        return backups
    
    def _cleanup_old_backups(self, file_path: str) -> int:
        """
        清理旧的备份文件，保留最多 max_backup_count 个
        
        Args:
            file_path: 原始文件路径
            
        Returns:
            删除的备份文件数量
        """
        if self.max_backup_count <= 0:
            return 0
        
        backups = self._get_existing_backups(file_path)
        removed_count = 0
        
        if len(backups) > self.max_backup_count:
            to_remove = backups[:len(backups) - self.max_backup_count]
            
            for backup_path in to_remove:
                try:
                    os.remove(backup_path)
                    logger.info(f"已删除旧备份: {backup_path}")
                    removed_count += 1
                except Exception as e:
                    logger.warning(f"删除旧备份失败 {backup_path}: {str(e)}")
        
        return removed_count
    
    def _create_backup(self, file_path: str) -> str:
        """
        创建文件备份（带时间戳命名 + 数量限制）
        
        Args:
            file_path: 原始文件路径
            
        Returns:
            备份文件路径
        """
        if not os.path.isfile(file_path):
            raise ValueError(f"要备份的文件不存在: {file_path}")
        
        try:
            self._cleanup_old_backups(file_path)
            
            backup_path = self._generate_backup_name(file_path)
            
            shutil.copy2(file_path, backup_path)
            logger.info(f"已创建备份: {backup_path}")
            
            return backup_path
            
        except Exception as e:
            logger.error(f"创建备份失败: {str(e)}")
            raise
    
    def clean_directory(self, directory: str) -> Dict[str, Any]:
        """
        清理目录中所有支持的文件
        
        Args:
            directory: 目标目录
            
        Returns:
            清理结果统计
        """
        files = self.scan_directory(directory)
        results = {
            'directory': directory,
            'total': len(files),
            'success': 0,
            'failed': 0,
            'total_original_size': 0,
            'total_cleaned_size': 0,
            'total_size_diff': 0,
            'files': [],
            'summary': {
                'total_cleaned_fields': 0,
                'gps_removed_count': 0,
                'xmp_removed_count': 0,
                'thumbnail_removed_count': 0,
                'custom_xml_removed_count': 0,
                'content_types_removed_count': 0
            }
        }
        
        for file_path, file_type in files:
            clean_result = self.clean_file(file_path, file_type)
            results['files'].append(clean_result)
            
            results['total_original_size'] += clean_result.get('original_size', 0)
            results['total_cleaned_size'] += clean_result.get('cleaned_size', 0)
            results['total_size_diff'] += clean_result.get('size_diff', 0)
            
            if clean_result['success']:
                results['success'] += 1
                results['summary']['total_cleaned_fields'] += len(clean_result.get('cleaned_fields', []))
                if clean_result.get('removed_gps'):
                    results['summary']['gps_removed_count'] += 1
                if clean_result.get('removed_xmp'):
                    results['summary']['xmp_removed_count'] += 1
                if clean_result.get('removed_thumbnail'):
                    results['summary']['thumbnail_removed_count'] += 1
                if clean_result.get('removed_custom_xml'):
                    results['summary']['custom_xml_removed_count'] += 1
                if clean_result.get('removed_content_types_entries', 0) > 0:
                    results['summary']['content_types_removed_count'] += clean_result.get('removed_content_types_entries', 0)
            else:
                results['failed'] += 1
        
        return results
    
    def print_detailed_report(self, results: Dict[str, Any]) -> None:
        """
        打印详细的清理报告
        
        Args:
            results: 清理结果
        """
        print("\n" + "=" * 70)
        print("详细清理报告")
        print("=" * 70)
        
        print(f"\n目录: {results['directory']}")
        print(f"总文件数: {results['total']}")
        print(f"成功: {results['success']}")
        print(f"失败: {results['failed']}")
        
        print("\n[文件大小统计]")
        print(f"  原始总大小: {self._format_size(results['total_original_size'])}")
        print(f"  清理后总大小: {self._format_size(results['total_cleaned_size'])}")
        print(f"  大小变化: {self._format_size_diff(results['total_size_diff'])}")
        
        print("\n[统计摘要]")
        print(f"  清理的字段总数: {results['summary']['total_cleaned_fields']}")
        print(f"  移除GPS数据的文件数: {results['summary']['gps_removed_count']}")
        print(f"  移除XMP元数据的文件数: {results['summary']['xmp_removed_count']}")
        print(f"  移除缩略图的文件数: {results['summary']['thumbnail_removed_count']}")
        print(f"  移除自定义XML的文件数: {results['summary']['custom_xml_removed_count']}")
        print(f"  移除Content_Types条目数: {results['summary']['content_types_removed_count']}")
        
        if results['files']:
            print("\n[文件详情]")
            for file_result in results['files']:
                status = "✓ 成功" if file_result['success'] else "✗ 失败"
                print(f"\n  {status}: {file_result['file_path']}")
                print(f"    类型: {file_result['file_type']}")
                
                if file_result['original_size'] > 0 and file_result['cleaned_size'] > 0:
                    original_str = self._format_size(file_result['original_size'])
                    cleaned_str = self._format_size(file_result['cleaned_size'])
                    size_diff_str = self._format_size_diff(file_result['size_diff'])
                    print(f"    大小: {original_str} → {cleaned_str} ({size_diff_str})")
                
                if file_result['cleaned_fields']:
                    print(f"    清理的字段数: {len(file_result['cleaned_fields'])}")
                
                if file_result['removed_gps']:
                    print(f"    ✓ 已移除GPS数据")
                
                if file_result['removed_xmp']:
                    print(f"    ✓ 已移除XMP元数据")
                
                if file_result['removed_thumbnail']:
                    print(f"    ✓ 已移除缩略图")
                
                if file_result['removed_custom_xml']:
                    print(f"    ✓ 已移除自定义XML")
                
                if file_result.get('removed_content_types_entries', 0) > 0:
                    print(f"    ✓ 已移除 {file_result['removed_content_types_entries']} 个Content_Types条目")
                
                if file_result['backup_path']:
                    print(f"    备份文件: {file_result['backup_path']}")
                
                if file_result['error']:
                    print(f"    错误: {file_result['error']}")
        
        if results['failed'] > 0:
            print("\n[失败的文件]")
            for file_result in results['files']:
                if not file_result['success']:
                    print(f"  - {file_result['file_path']}: {file_result.get('error', '未知错误')}")


def main():
    """主函数"""
    parser = argparse.ArgumentParser(
        description='递归扫描并清除Office文档、PDF和图片中的隐私元数据'
    )
    parser.add_argument('directory', help='要扫描的目录路径')
    parser.add_argument(
        '-r', '--recursive', 
        action='store_true', 
        default=True,
        help='递归扫描子目录（默认：True）'
    )
    parser.add_argument(
        '--no-recursive', 
        action='store_true',
        help='不递归扫描子目录'
    )
    parser.add_argument(
        '-b', '--backup', 
        action='store_true', 
        default=True,
        help='在清理前备份文件（默认：True）'
    )
    parser.add_argument(
        '--no-backup', 
        action='store_true',
        help='不创建备份文件'
    )
    parser.add_argument(
        '--backup-dir',
        help='备份文件存放目录（默认在原文件同目录）'
    )
    parser.add_argument(
        '--max-backups',
        type=int,
        default=MetadataCleaner.DEFAULT_MAX_BACKUP_COUNT,
        help=f'每个文件的最大备份数量（默认：{MetadataCleaner.DEFAULT_MAX_BACKUP_COUNT}）'
    )
    parser.add_argument(
        '-v', '--verbose', 
        action='store_true',
        help='显示详细输出'
    )
    parser.add_argument(
        '-d', '--detailed', 
        action='store_true',
        help='显示详细的清理报告'
    )
    
    args = parser.parse_args()
    
    log_level = logging.DEBUG if args.verbose else logging.INFO
    logging.basicConfig(
        level=log_level,
        format='%(asctime)s - %(levelname)s - %(message)s'
    )
    
    recursive = args.recursive and not args.no_recursive
    backup = args.backup and not args.no_backup
    
    if not os.path.isdir(args.directory):
        print(f"错误：目录不存在 - {args.directory}")
        sys.exit(1)
    
    print(f"开始扫描目录: {args.directory}")
    print(f"递归扫描: {recursive}")
    print(f"创建备份: {backup}")
    if args.backup_dir:
        print(f"备份目录: {args.backup_dir}")
    print(f"每个文件最大备份数: {args.max_backups}")
    print("-" * 70)
    
    cleaner = MetadataCleaner(
        recursive=recursive, 
        backup=backup,
        backup_dir=args.backup_dir,
        max_backup_count=args.max_backups
    )
    
    try:
        files = cleaner.scan_directory(args.directory)
        print(f"找到 {len(files)} 个支持的文件:")
        for file_path, file_type in files:
            print(f"  - {file_path} ({file_type})")
        print("-" * 70)
        
        results = cleaner.clean_directory(args.directory)
        
        print("\n" + "=" * 70)
        print("清理结果")
        print("=" * 70)
        print(f"  总文件数: {results['total']}")
        print(f"  成功: {results['success']}")
        print(f"  失败: {results['failed']}")
        
        if results['total_original_size'] > 0:
            print(f"\n  原始总大小: {cleaner._format_size(results['total_original_size'])}")
            print(f"  清理后总大小: {cleaner._format_size(results['total_cleaned_size'])}")
            print(f"  大小变化: {cleaner._format_size_diff(results['total_size_diff'])}")
        
        if args.detailed or args.verbose:
            cleaner.print_detailed_report(results)
        elif results['failed'] > 0:
            print("\n失败的文件:")
            for file_info in results['files']:
                if not file_info['success']:
                    error = file_info.get('error', '未知错误')
                    print(f"  - {file_info['file_path']}: {error}")
                    
    except Exception as e:
        print(f"错误: {str(e)}")
        logger.exception("执行过程中发生异常")
        sys.exit(1)


if __name__ == '__main__':
    main()
