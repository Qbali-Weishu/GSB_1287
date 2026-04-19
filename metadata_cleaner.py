#!/usr/bin/env python3
"""
元数据清理工具 - 递归扫描并清除Office文档、PDF和图片中的隐私元数据
"""

import os
import sys
import argparse
import logging
from typing import List, Tuple, Optional, Dict, Any

from core.office_cleaner import OfficeCleaner
from core.pdf_cleaner import PDFCleaner
from core.image_cleaner import ImageCleaner


class MetadataCleaner:
    """元数据清理器主类"""
    
    SUPPORTED_EXTENSIONS = {
        '.docx': 'office',
        '.xlsx': 'office',
        '.pdf': 'pdf',
        '.jpg': 'image',
        '.jpeg': 'image'
    }
    
    def __init__(self, recursive: bool = True, backup: bool = True, backup_dir: str = None):
        """
        初始化元数据清理器
        
        Args:
            recursive: 是否递归扫描子目录
            backup: 是否在清理前备份文件
            backup_dir: 备份文件存放目录（可选，默认在原文件同目录）
        """
        self.recursive = recursive
        self.backup = backup
        self.backup_dir = backup_dir
        self.logger = logging.getLogger(__name__)
        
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
            'error': None
        }
        
        if not os.path.isfile(file_path):
            result['error'] = f"文件不存在: {file_path}"
            self.logger.error(result['error'])
            return result
        
        try:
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
                    result['error'] = clean_result.get('error')
                else:
                    result['success'] = clean_result
                
                if result['success']:
                    self.logger.info(f"成功清理元数据: {file_path}")
                    if result['cleaned_fields']:
                        self.logger.debug(f"  清理的字段: {result['cleaned_fields']}")
                else:
                    self.logger.error(f"清理失败: {file_path}")
                    if result['error']:
                        self.logger.error(f"  错误: {result['error']}")
                
                return result
            else:
                result['error'] = f"不支持的文件类型: {file_type}"
                self.logger.error(result['error'])
                return result
                
        except Exception as e:
            result['error'] = f"清理文件时出错: {str(e)}"
            self.logger.error(result['error'])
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
    
    def _create_backup(self, file_path: str) -> str:
        """
        创建文件备份
        
        Args:
            file_path: 原始文件路径
            
        Returns:
            备份文件路径
        """
        import shutil
        
        if self.backup_dir:
            if not os.path.exists(self.backup_dir):
                os.makedirs(self.backup_dir, exist_ok=True)
            filename = os.path.basename(file_path)
            backup_path = os.path.join(self.backup_dir, f"{filename}.bak")
        else:
            backup_path = f"{file_path}.bak"
        
        counter = 1
        original_backup_path = backup_path
        while os.path.exists(backup_path):
            backup_path = f"{original_backup_path}.{counter}"
            counter += 1
        
        shutil.copy2(file_path, backup_path)
        self.logger.info(f"已创建备份: {backup_path}")
        
        return backup_path
    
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
            'files': [],
            'summary': {
                'total_cleaned_fields': 0,
                'gps_removed_count': 0,
                'xmp_removed_count': 0,
                'custom_xml_removed_count': 0
            }
        }
        
        for file_path, file_type in files:
            clean_result = self.clean_file(file_path, file_type)
            results['files'].append(clean_result)
            
            if clean_result['success']:
                results['success'] += 1
                results['summary']['total_cleaned_fields'] += len(clean_result.get('cleaned_fields', []))
                if clean_result.get('removed_gps'):
                    results['summary']['gps_removed_count'] += 1
                if clean_result.get('removed_xmp'):
                    results['summary']['xmp_removed_count'] += 1
                if clean_result.get('removed_custom_xml'):
                    results['summary']['custom_xml_removed_count'] += 1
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
        
        print("\n[统计摘要]")
        print(f"  清理的字段总数: {results['summary']['total_cleaned_fields']}")
        print(f"  移除GPS数据的文件数: {results['summary']['gps_removed_count']}")
        print(f"  移除XMP元数据的文件数: {results['summary']['xmp_removed_count']}")
        print(f"  移除自定义XML的文件数: {results['summary']['custom_xml_removed_count']}")
        
        if results['files']:
            print("\n[文件详情]")
            for file_result in results['files']:
                status = "✓ 成功" if file_result['success'] else "✗ 失败"
                print(f"\n  {status}: {file_result['file_path']}")
                print(f"    类型: {file_result['file_type']}")
                
                if file_result['cleaned_fields']:
                    print(f"    清理的字段: {', '.join(file_result['cleaned_fields'])}")
                
                if file_result['removed_gps']:
                    print(f"    ✓ 已移除GPS数据")
                
                if file_result['removed_xmp']:
                    print(f"    ✓ 已移除XMP元数据")
                
                if file_result['removed_custom_xml']:
                    print(f"    ✓ 已移除自定义XML")
                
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
    print("-" * 70)
    
    cleaner = MetadataCleaner(
        recursive=recursive, 
        backup=backup,
        backup_dir=args.backup_dir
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
        
        if args.detailed or args.verbose:
            cleaner.print_detailed_report(results)
        elif results['failed'] > 0:
            print("\n失败的文件:")
            for file_info in results['files']:
                if not file_info['success']:
                    print(f"  - {file_info['path']}: {file_info.get('error', '未知错误')}")
                    
    except Exception as e:
        print(f"错误: {str(e)}")
        logging.exception("执行过程中发生异常")
        sys.exit(1)


if __name__ == '__main__':
    main()
