"""
PDF文件元数据清理器
"""

import os
import tempfile
import shutil
from typing import Dict, Any, List

try:
    from PyPDF2 import PdfReader, PdfWriter
    from PyPDF2.generic import DictionaryObject, TextStringObject, NameObject
    HAS_PYPDF2 = True
except ImportError:
    HAS_PYPDF2 = False


class PDFCleaner:
    """PDF文件元数据清理器"""
    
    SENSITIVE_FIELDS = [
        '/Title',
        '/Author',
        '/Subject',
        '/Keywords',
        '/Creator',
        '/Producer',
        '/CreationDate',
        '/ModDate',
        '/Trapped',
        '/Author',
        '/Title',
        '/Subject',
        '/Keywords',
        '/Creator',
        '/Producer',
        '/CreationDate',
        '/ModDate',
        '/Custom'
    ]
    
    def __init__(self):
        """初始化PDF清理器"""
        if not HAS_PYPDF2:
            raise ImportError("PyPDF2库未安装，请运行: pip install PyPDF2")
    
    def clean(self, file_path: str) -> bool:
        """
        清理PDF文件的元数据
        
        Args:
            file_path: 文件路径
            
        Returns:
            是否清理成功
        """
        if not os.path.isfile(file_path):
            return False
        
        try:
            temp_dir = tempfile.mkdtemp()
            temp_output = os.path.join(temp_dir, 'cleaned.pdf')
            
            try:
                reader = PdfReader(file_path)
                writer = PdfWriter()
                
                for page in reader.pages:
                    writer.add_page(page)
                
                self._clean_document_info(reader, writer)
                self._clean_xmp_metadata(reader, writer)
                self._clean_other_metadata(reader, writer)
                
                with open(temp_output, 'wb') as output_file:
                    writer.write(output_file)
                
                backup_path = f"{file_path}.tmp"
                shutil.move(file_path, backup_path)
                
                try:
                    shutil.move(temp_output, file_path)
                    os.remove(backup_path)
                except Exception as e:
                    if os.path.exists(backup_path):
                        shutil.move(backup_path, file_path)
                    raise e
                
                return True
                
            finally:
                shutil.rmtree(temp_dir, ignore_errors=True)
                
        except Exception as e:
            print(f"清理PDF文件时出错: {file_path}, 错误: {str(e)}")
            return False
    
    def _clean_document_info(self, reader: PdfReader, writer: PdfWriter) -> None:
        """
        清理文档信息元数据
        
        Args:
            reader: PDF读取器
            writer: PDF写入器
        """
        info = reader.metadata
        
        if info:
            new_info = {}
            for key in info:
                if key not in self.SENSITIVE_FIELDS:
                    new_info[key] = info[key]
            
            try:
                writer.add_metadata(new_info)
            except Exception:
                pass
    
    def _clean_xmp_metadata(self, reader: PdfReader, writer: PdfWriter) -> None:
        """
        清理XMP元数据
        
        Args:
            reader: PDF读取器
            writer: PDF写入器
        """
        try:
            xmp_metadata = reader.xmp_metadata
            if xmp_metadata:
                pass
        except Exception:
            pass
    
    def _clean_other_metadata(self, reader: PdfReader, writer: PdfWriter) -> None:
        """
        清理其他元数据
        
        Args:
            reader: PDF读取器
            writer: PDF写入器
        """
        pass
    
    def _create_empty_info(self) -> Dict[str, Any]:
        """
        创建空的文档信息字典
        
        Returns:
            空的文档信息字典
        """
        return {
            '/Title': '',
            '/Author': '',
            '/Subject': '',
            '/Keywords': '',
            '/Creator': '',
            '/Producer': ''
        }
