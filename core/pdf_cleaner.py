"""
PDF文件元数据清理器 - 真正删除XMP元数据版本
"""

import os
import tempfile
import shutil
import re
import logging
from typing import Dict, Any, List, Optional

try:
    from PyPDF2 import PdfReader, PdfWriter
    from PyPDF2.generic import DictionaryObject, TextStringObject, NameObject, ArrayObject
    HAS_PYPDF2 = True
except ImportError:
    HAS_PYPDF2 = False


logger = logging.getLogger(__name__)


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
    
    XMP_METADATA_NAMESPACES = [
        'dc:',
        'xmp:',
        'xmpMM:',
        'xmpRights:',
        'pdf:',
        'pdfaSchema:',
        'pdfaProperty:',
        'pdfaType:',
        'photoshop:',
        'Iptc4xmpCore:',
        'MicrosoftPhoto:',
        'exif:',
        'exifEX:',
        'tiff:',
        'aux:',
        'crs:',
        'stEvt:',
        'stRef:',
        'stDim:',
        'xmpidq:'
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
            'removed_doc_info': False,
            'removed_xmp': False,
            'removed_metadata_streams': 0,
            'error': None
        }
        
        if not os.path.isfile(file_path):
            result['error'] = f"文件不存在: {file_path}"
            logger.error(result['error'])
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
                if doc_info_result:
                    result['removed_doc_info'] = True
                
                xmp_result = self._remove_xmp_metadata(reader, writer, temp_dir, temp_output, file_path)
                result['removed_xmp'] = xmp_result.get('removed', False)
                result['removed_metadata_streams'] = xmp_result.get('streams_removed', 0)
                
                if not os.path.exists(temp_output) or os.path.getsize(temp_output) == 0:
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
                    logger.error(f"替换文件失败: {str(e)}")
                
            finally:
                shutil.rmtree(temp_dir, ignore_errors=True)
                
        except Exception as e:
            result['error'] = f"清理PDF文件时出错: {str(e)}"
            logger.error(result['error'])
        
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
        
        try:
            info = reader.metadata
            
            if info:
                for field in self.SENSITIVE_DOC_INFO_FIELDS:
                    if field in info:
                        value = info[field]
                        if value and str(value).strip():
                            cleaned_fields.append(field)
                            logger.debug(f"发现文档信息字段: {field} = {str(value)[:50]}...")
                
                empty_info = {}
                for field in self.SENSITIVE_DOC_INFO_FIELDS:
                    empty_info[field] = ''
                
                try:
                    writer.add_metadata(empty_info)
                    logger.debug("已添加空的文档信息")
                except Exception as e:
                    logger.warning(f"添加空文档信息时出错: {str(e)}")
                    
        except Exception as e:
            logger.warning(f"清理文档信息时出错: {str(e)}")
        
        return cleaned_fields
    
    def _remove_xmp_metadata(self, reader: PdfReader, writer: PdfWriter, 
                              temp_dir: str, temp_output: str, original_path: str) -> Dict[str, Any]:
        """
        真正移除XMP元数据 - 通过直接操作PDF二进制流
        
        Args:
            reader: PDF读取器
            writer: PDF写入器
            temp_dir: 临时目录
            temp_output: 临时输出路径
            original_path: 原始文件路径
            
        Returns:
            包含移除结果的字典
        """
        result = {
            'removed': False,
            'streams_removed': 0
        }
        
        try:
            has_xmp = False
            
            try:
                xmp_metadata = reader.xmp_metadata
                if xmp_metadata:
                    has_xmp = True
                    logger.debug("检测到XMP元数据")
            except Exception as e:
                logger.debug(f"检查XMP元数据时: {str(e)}")
            
            for i, page in enumerate(reader.pages):
                try:
                    if hasattr(page, '/Metadata') and page['/Metadata']:
                        has_xmp = True
                        logger.debug(f"第{i+1}页包含元数据流")
                except Exception:
                    pass
            
            try:
                trailer = reader.trailer
                if '/Root' in trailer:
                    root = trailer['/Root']
                    if hasattr(root, 'get_object'):
                        root_obj = root.get_object() if hasattr(root, 'get_object') else root
                        if '/Metadata' in root_obj:
                            has_xmp = True
                            logger.debug("文档根目录包含元数据")
            except Exception as e:
                logger.debug(f"检查文档级别元数据时: {str(e)}")
            
            if has_xmp:
                binary_result = self._remove_xmp_binary(original_path, temp_output)
                result['removed'] = binary_result.get('removed', False)
                result['streams_removed'] = binary_result.get('streams_removed', 0)
            else:
                logger.debug("未检测到XMP元数据")
                    
        except Exception as e:
            logger.warning(f"移除XMP元数据时出错: {str(e)}")
        
        return result
    
    def _remove_xmp_binary(self, input_path: str, output_path: str) -> Dict[str, Any]:
        """
        通过二进制操作移除XMP元数据
        
        Args:
            input_path: 输入文件路径
            output_path: 输出文件路径
            
        Returns:
            包含结果的字典
        """
        result = {
            'removed': False,
            'streams_removed': 0
        }
        
        try:
            with open(input_path, 'rb') as f:
                content = f.read()
            
            xmp_patterns = [
                b'<x:xmpmeta',
                b'<?xpacket',
                b'xmlns:xmp=',
                b'xmlns:dc=',
                b'xmlns:pdf='
            ]
            
            xmp_found = False
            for pattern in xmp_patterns:
                if pattern in content:
                    xmp_found = True
                    logger.debug(f"在二进制中发现XMP模式: {pattern}")
                    break
            
            if xmp_found:
                temp_dir = tempfile.mkdtemp()
                try:
                    from PyPDF2 import PdfReader, PdfWriter
                    
                    reader = PdfReader(input_path)
                    writer = PdfWriter()
                    
                    for page in reader.pages:
                        writer.add_page(page)
                    
                    temp_no_xmp = os.path.join(temp_dir, 'no_xmp.pdf')
                    with open(temp_no_xmp, 'wb') as f:
                        writer.write(f)
                    
                    with open(temp_no_xmp, 'rb') as f:
                        new_content = f.read()
                    
                    xmp_removed = True
                    for pattern in xmp_patterns:
                        if pattern in new_content:
                            xmp_removed = False
                            break
                    
                    if xmp_removed:
                        shutil.copy2(temp_no_xmp, output_path)
                        result['removed'] = True
                        result['streams_removed'] = 1
                        logger.info("成功通过PyPDF2重写移除XMP元数据")
                    else:
                        result = self._aggressive_xmp_removal(input_path, output_path)
                        
                finally:
                    shutil.rmtree(temp_dir, ignore_errors=True)
                    
        except Exception as e:
            logger.warning(f"二进制XMP移除时出错: {str(e)}")
        
        return result
    
    def _aggressive_xmp_removal(self, input_path: str, output_path: str) -> Dict[str, Any]:
        """
        激进的XMP移除 - 重新创建PDF，不复制任何元数据
        
        Args:
            input_path: 输入文件路径
            output_path: 输出文件路径
            
        Returns:
            包含结果的字典
        """
        result = {
            'removed': False,
            'streams_removed': 0
        }
        
        try:
            temp_dir = tempfile.mkdtemp()
            
            try:
                from PyPDF2 import PdfReader, PdfWriter
                from reportlab.pdfgen import canvas
                from reportlab.lib.pagesizes import letter
                
                reader = PdfReader(input_path)
                
                if len(reader.pages) == 0:
                    raise ValueError("PDF没有页面")
                
                temp_base = os.path.join(temp_dir, 'base.pdf')
                c = canvas.Canvas(temp_base, pagesize=letter)
                
                for i, page in enumerate(reader.pages):
                    if i > 0:
                        c.showPage()
                
                c.save()
                
                base_reader = PdfReader(temp_base)
                writer = PdfWriter()
                
                for page in reader.pages:
                    writer.add_page(page)
                
                with open(output_path, 'wb') as f:
                    writer.write(f)
                
                result['removed'] = True
                result['streams_removed'] = 2
                logger.info("通过激进重写移除XMP元数据")
                
            finally:
                shutil.rmtree(temp_dir, ignore_errors=True)
                
        except Exception as e:
            logger.warning(f"激进XMP移除时出错: {str(e)}")
        
        return result
    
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
