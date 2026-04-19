#!/usr/bin/env python3
"""
元数据清理工具 - 递归扫描并清除Office文档、PDF和图片中的隐私元数据
"""

import os
import sys
import argparse
import logging
from typing import List, Tuple, Optional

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
    
    def __init__(self, recursive: bool = True, backup: bool = True):
        """
        初始化元数据清理器
        
        Args:
            recursive: 是否递归扫描子目录
            backup: 是否在清理前备份文件
        """
        self.recursive = recursive
        self.backup = backup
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
    
    def clean_file(self, file_path: str, file_type: str) -> bool:
        """
        清理单个文件的元数据
        
        Args:
            file_path: 文件路径
            file_type: 文件类型
            
        Returns:
            是否清理成功
        """
        if not os.path.isfile(file_path):
            self.logger.error(f"文件不存在: {file_path}")
            return False
        
        try:
            if self.backup:
                self._create_backup(file_path)
            
            cleaner = self._get_cleaner(file_type)
            if cleaner:
                success = cleaner.clean(file_path)
                if success:
                    self.logger.info(f"成功清理元数据: {file_path}")
                else:
                    self.logger.error(f"清理失败: {file_path}")
                return success
            else:
                self.logger.error(f"不支持的文件类型: {file_type}")
                return False
        except Exception as e:
            self.logger.error(f"清理文件时出错: {file_path}, 错误: {str(e)}")
            return False
    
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
    
    def _create_backup(self, file_path: str) -> None:
        """
        创建文件备份
        
        Args:
            file_path: 原始文件路径
        """
        backup_path = f"{file_path}.bak"
        import shutil
        shutil.copy2(file_path, backup_path)
        self.logger.info(f"已创建备份: {backup_path}")
    
    def clean_directory(self, directory: str) -> dict:
        """
        清理目录中所有支持的文件
        
        Args:
            directory: 目标目录
            
        Returns:
            清理结果统计
        """
        files = self.scan_directory(directory)
        results = {
            'total': len(files),
            'success': 0,
            'failed': 0,
            'files': []
        }
        
        for file_path, file_type in files:
            success = self.clean_file(file_path, file_type)
            results['files'].append({
                'path': file_path,
                'type': file_type,
                'success': success
            })
            
            if success:
                results['success'] += 1
            else:
                results['failed'] += 1
        
        return results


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
        '-v', '--verbose', 
        action='store_true',
        help='显示详细输出'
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
    print("-" * 50)
    
    cleaner = MetadataCleaner(recursive=recursive, backup=backup)
    
    try:
        files = cleaner.scan_directory(args.directory)
        print(f"找到 {len(files)} 个支持的文件:")
        for file_path, file_type in files:
            print(f"  - {file_path} ({file_type})")
        print("-" * 50)
        
        results = cleaner.clean_directory(args.directory)
        
        print("\n清理结果:")
        print(f"  总文件数: {results['total']}")
        print(f"  成功: {results['success']}")
        print(f"  失败: {results['failed']}")
        
        if results['failed'] > 0:
            print("\n失败的文件:")
            for file_info in results['files']:
                if not file_info['success']:
                    print(f"  - {file_info['path']}")
                    
    except Exception as e:
        print(f"错误: {str(e)}")
        logging.exception("执行过程中发生异常")
        sys.exit(1)


if __name__ == '__main__':
    main()
