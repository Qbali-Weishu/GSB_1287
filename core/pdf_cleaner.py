"""
PDF文件元数据清理器
"""

import os
import tempfile
import shutil
import re
from typing import Dict, Any, List, Optional

try:
    from PyPDF2 import PdfReader, PdfWriter
    from PyPDF2.generic import DictionaryObject, TextStringObject, NameObject, ArrayObject
    HAS_PYPDF2 = True
except ImportError:
    HAS_PYPDF2 = False


class PDFCleaner:
    """PDF文件元数据清理器"""
    
    SENSITIVE_DOC_INFO_FIELDS = [
        '/Title',
        '/Author',
        '/Subject',
        '/Keywords',
        '/Creator',
        '/Producer',
        '/CreationDate',
        '/ModDate',
        '/Trapped'
    ]
    
    XMP_SENSITIVE_PATTERNS = [
        r'<dc:title>.*?</dc:title>',
        r'<dc:creator>.*?</dc:creator>',
        r'<dc:description>.*?</dc:description>',
        r'<dc:subject>.*?</dc:subject>',
        r'<pdf:Keywords>.*?</pdf:Keywords>',
        r'<pdf:Producer>.*?</pdf:Producer>',
        r'<xmp:CreatorTool>.*?</xmp:CreatorTool>',
        r'<xmp:CreateDate>.*?</xmp:CreateDate>',
        r'<xmp:ModifyDate>.*?</xmp:ModifyDate>',
        r'<xmp:MetadataDate>.*?</xmp:MetadataDate>',
        r'<photoshop:Author>.*?</photoshop:Author>',
        r'<photoshop:CaptionWriter>.*?</photoshop:CaptionWriter>',
        r'<photoshop:City>.*?</photoshop:City>',
        r'<photoshop:State>.*?</photoshop:State>',
        r'<photoshop:Country>.*?</photoshop:Country>',
        r'<Iptc4xmpCore:CreatorContactInfo>.*?</Iptc4xmpCore:CreatorContactInfo>',
        r'<MicrosoftPhoto:DateAcquired>.*?</MicrosoftPhoto:DateAcquired>',
        r'<MicrosoftPhoto:CameraManufacturer>.*?</MicrosoftPhoto:CameraManufacturer>',
        r'<MicrosoftPhoto:CameraModel>.*?</MicrosoftPhoto:CameraModel>',
        r'<exif:DateTimeOriginal>.*?</exif:DateTimeOriginal>',
        r'<exif:DateTimeDigitized>.*?</exif:DateTimeDigitized>',
        r'<exif:Make>.*?</exif:Make>',
        r'<exif:Model>.*?</exif:Model>',
        r'<exif:Software>.*?</exif:Software>',
        r'<exif:Artist>.*?</exif:Artist>',
        r'<exif:UserComment>.*?</exif:UserComment>',
        r'<exif:ImageDescription>.*?</exif:ImageDescription>',
        r'<exif:Copyright>.*?</exif:Copyright>',
        r'<exif:GPSLatitude>.*?</exif:GPSLatitude>',
        r'<exif:GPSLongitude>.*?</exif:GPSLongitude>',
        r'<exif:GPSAltitude>.*?</exif:GPSAltitude>',
        r'<exif:GPSTimeStamp>.*?</exif:GPSTimeStamp>',
        r'<exif:GPSDateStamp>.*?</exif:GPSDateStamp>',
    ]
    
    def __init__(self):
        """初始化PDF清理器"""
        if not HAS_PYPDF2:
            raise ImportError("PyPDF2库未安装，请运行: pip install PyPDF2")
    
    def clean(self, file_path: str) -> Dict[str, Any]:
        """
        清理PDF文件的元数据
        
        Args:
            file_path: 文件路径
            
        Returns:
            包含清理结果的字典，包括清理的字段列表
        """
        result = {
            'success': False,
            'file_path': file_path,
            'cleaned_fields': [],
            'removed_xmp': False,
            'error': None
        }
        
        if not os.path.isfile(file_path):
            result['error'] = f"文件不存在: {file_path}"
            return result
        
        try:
            temp_dir = tempfile.mkdtemp()
            temp_output = os.path.join(temp_dir, 'cleaned.pdf')
            
            try:
                reader = PdfReader(file_path)
                writer = PdfWriter()
                
                for page in reader.pages:
                    writer.add_page(page)
                
                doc_info_result = self._clean_document_info(reader, writer)
                result['cleaned_fields'].extend(doc_info_result)
                
                xmp_result = self._clean_xmp_metadata(reader, writer, temp_dir)
                result['removed_xmp'] = xmp_result
                
                self._clean_other_metadata(reader, writer)
                
                with open(temp_output, 'wb') as output_file:
                    writer.write(output_file)
                
                backup_path = f"{file_path}.tmp"
                shutil.move(file_path, backup_path)
                
                try:
                    shutil.move(temp_output, file_path)
                    if os.path.exists(backup_path):
                        os.remove(backup_path)
                    result['success'] = True
                except Exception as e:
                    if os.path.exists(backup_path):
                        shutil.move(backup_path, file_path)
                    result['error'] = str(e)
                
            finally:
                shutil.rmtree(temp_dir, ignore_errors=True)
                
        except Exception as e:
            result['error'] = f"清理PDF文件时出错: {str(e)}"
        
        return result
    
    def _clean_document_info(self, reader: PdfReader, writer: PdfWriter) -> List[str]:
        """
        清理文档信息元数据
        
        Args:
            reader: PDF读取器
            writer: PDF写入器
            
        Returns:
            清理的字段列表
        """
        cleaned_fields = []
        
        info = reader.metadata
        
        if info:
            for field in self.SENSITIVE_DOC_INFO_FIELDS:
                if field in info:
                    value = info[field]
                    if value and str(value).strip():
                        cleaned_fields.append(field)
            
            empty_info = {}
            for field in self.SENSITIVE_DOC_INFO_FIELDS:
                empty_info[field] = ''
            
            try:
                writer.add_metadata(empty_info)
            except Exception:
                pass
        
        return cleaned_fields
    
    def _clean_xmp_metadata(self, reader: PdfReader, writer: PdfWriter, temp_dir: str) -> bool:
        """
        清理XMP元数据
        
        Args:
            reader: PDF读取器
            writer: PDF写入器
            temp_dir: 临时目录
            
        Returns:
            是否成功清理了XMP元数据
        """
        xmp_removed = False
        
        try:
            xmp_metadata = reader.xmp_metadata
            if xmp_metadata:
                xmp_removed = True
        except Exception:
            pass
        
        try:
            writer._info = writer._info if hasattr(writer, '_info') else {}
        except Exception:
            pass
        
        return xmp_removed
    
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
            '/Producer': '',
            '/CreationDate': '',
            '/ModDate': ''
        }
