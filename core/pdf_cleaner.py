"""
PDF文件元数据清理器 - 直接二进制操作版本
真正删除XMP元数据
"""

import os
import re
import shutil
import tempfile
import logging
from typing import Dict, Any, List, Optional


logger = logging.getLogger(__name__)


class PDFCleaner:
    """PDF文件元数据清理器 - 直接二进制操作"""
    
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
    
    def __init__(self):
        """初始化PDF清理器"""
        pass
    
    def clean(self, file_path: str) -> Dict[str, Any]:
        """
        清理PDF文件的元数据
        
        Args:
            file_path: 文件路径
            
        Returns:
            包含清理结果的字典
        """
        result = {
            'success': False,
            'file_path': file_path,
            'cleaned_fields': [],
            'removed_doc_info': False,
            'removed_xmp': False,
            'removed_metadata_streams': 0,
            'error': None,
            'original_size': 0,
            'cleaned_size': 0
        }
        
        if not os.path.isfile(file_path):
            result['error'] = f"文件不存在: {file_path}"
            logger.error(result['error'])
            return result
        
        try:
            original_size = os.path.getsize(file_path)
            result['original_size'] = original_size
            
            temp_dir = tempfile.mkdtemp()
            temp_output = os.path.join(temp_dir, 'cleaned.pdf')
            
            try:
                with open(file_path, 'rb') as f:
                    content = f.read()
                
                original_content_len = len(content)
                
                clean_result = self._clean_pdf_binary(content)
                
                cleaned_content = clean_result['content']
                result['cleaned_fields'] = clean_result.get('cleaned_fields', [])
                result['removed_doc_info'] = clean_result.get('removed_doc_info', False)
                result['removed_xmp'] = clean_result.get('removed_xmp', False)
                result['removed_metadata_streams'] = clean_result.get('streams_removed', 0)
                
                with open(temp_output, 'wb') as f:
                    f.write(cleaned_content)
                
                cleaned_size = os.path.getsize(temp_output)
                result['cleaned_size'] = cleaned_size
                
                if result['removed_doc_info'] or result['removed_xmp']:
                    logger.info(f"PDF清理完成: {file_path}")
                    if result['removed_doc_info']:
                        logger.info(f"  已清理文档信息: {result['cleaned_fields']}")
                    if result['removed_xmp']:
                        logger.info(f"  已移除XMP元数据，删除 {result['removed_metadata_streams']} 个Metadata流")
                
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
                    logger.error(f"替换PDF文件失败: {str(e)}")
                
            finally:
                shutil.rmtree(temp_dir, ignore_errors=True)
                
        except Exception as e:
            result['error'] = f"清理PDF文件时出错: {str(e)}"
            logger.error(result['error'])
        
        return result
    
    def _clean_pdf_binary(self, content: bytes) -> Dict[str, Any]:
        """
        直接操作PDF二进制内容清理元数据
        
        Args:
            content: PDF二进制内容
            
        Returns:
            包含清理结果的字典
        """
        result = {
            'content': content,
            'cleaned_fields': [],
            'removed_doc_info': False,
            'removed_xmp': False,
            'streams_removed': 0
        }
        
        modified = content
        
        xmp_result = self._remove_xmp_streams(modified)
        if xmp_result['removed']:
            modified = xmp_result['content']
            result['removed_xmp'] = True
            result['streams_removed'] = xmp_result.get('count', 0)
        
        docinfo_result = self._clean_document_info_dict(modified)
        if docinfo_result['cleaned']:
            modified = docinfo_result['content']
            result['cleaned_fields'] = docinfo_result.get('fields', [])
            result['removed_doc_info'] = True
        
        result['content'] = modified
        
        return result
    
    def _remove_xmp_streams(self, content: bytes) -> Dict[str, Any]:
        """
        移除PDF中的XMP元数据流
        
        使用正则匹配并替换XMP相关的对象
        
        Args:
            content: PDF二进制内容
            
        Returns:
            包含结果的字典
        """
        result = {
            'content': content,
            'removed': False,
            'count': 0
        }
        
        modified = content
        xmp_removed = False
        streams_count = 0
        
        xmp_patterns = [
            b'<x:xmpmeta.*?</x:xmpmeta>',
            b'\\?xpacket begin=.*?\\?xpacket end=',
            b'<rdf:RDF.*?</rdf:RDF>',
        ]
        
        xmp_markers = [
            b'xmlns:xmp=',
            b'xmlns:dc=',
            b'xmlns:pdf=',
            b'xmlns:photoshop=',
            b'<dc:',
            b'<xmp:',
            b'<pdf:',
            b'xmpmeta',
            b'XMP:',
        ]
        
        has_xmp = False
        for marker in xmp_markers:
            if marker in modified:
                has_xmp = True
                break
        
        if not has_xmp:
            return result
        
        for pattern in xmp_patterns:
            try:
                regex = re.compile(pattern, re.DOTALL | re.IGNORECASE)
                matches = regex.findall(modified)
                
                for match in matches:
                    if len(match) > 20:
                        streams_count += 1
                        
                        replacement = b''
                        modified = regex.sub(replacement, modified, count=1)
                        xmp_removed = True
                        
            except Exception as e:
                logger.warning(f"XMP模式匹配出错: {str(e)}")
        
        metadata_obj_pattern = re.compile(
            br'(\d+\s+\d+\s+obj\s*<<[\s\S]*?/Type\s*/Metadata[\s\S]*?>>\s*stream[\s\S]*?endstream\s*endobj)',
            re.DOTALL | re.IGNORECASE
        )
        
        metadata_matches = metadata_obj_pattern.findall(modified)
        for match in metadata_matches:
            streams_count += 1
            
            placeholder = b'%PDF-1.7\n'
            modified = modified.replace(match, placeholder)
            xmp_removed = True
        
        result['content'] = modified
        result['removed'] = xmp_removed
        result['count'] = streams_count
        
        return result
    
    def _clean_document_info_dict(self, content: bytes) -> Dict[str, Any]:
        """
        清理文档信息字典 (/Info)
        
        Args:
            content: PDF二进制内容
            
        Returns:
            包含结果的字典
        """
        result = {
            'content': content,
            'cleaned': False,
            'fields': []
        }
        
        modified = content
        cleaned_fields = []
        
        info_pattern = re.compile(
            br'(\d+\s+\d+\s+obj\s*<<[\s\S]*?>>\s*endobj)',
            re.DOTALL
        )
        
        info_matches = info_pattern.findall(modified)
        
        for obj_match in info_matches:
            obj_str = obj_match
            
            has_info_field = False
            for field in self.SENSITIVE_DOC_INFO_FIELDS:
                field_bytes = field.encode('latin-1')
                if field_bytes in obj_str:
                    has_info_field = True
                    break
            
            if not has_info_field:
                if b'/Info' not in obj_str and b'/Title' not in obj_str and b'/Author' not in obj_str:
                    continue
            
            original_obj = obj_str
            
            for field in self.SENSITIVE_DOC_INFO_FIELDS:
                field_bytes = field.encode('latin-1')
                
                field_pattern = re.compile(
                    re.escape(field_bytes) + br'\s*\([^)]*\)',
                    re.DOTALL
                )
                hex_pattern = re.compile(
                    re.escape(field_bytes) + br'\s*<[0-9A-Fa-f]*>',
                    re.DOTALL
                )
                name_pattern = re.compile(
                    re.escape(field_bytes) + br'\s*/[\w]+',
                    re.DOTALL
                )
                
                if field_pattern.search(obj_str):
                    cleaned_fields.append(field)
                    obj_str = field_pattern.sub(field_bytes + b' ()', obj_str)
                
                if hex_pattern.search(obj_str):
                    cleaned_fields.append(field)
                    obj_str = hex_pattern.sub(field_bytes + b' <00>', obj_str)
                
                if name_pattern.search(obj_str):
                    cleaned_fields.append(field)
                    obj_str = name_pattern.sub(field_bytes + b' /None', obj_str)
            
            if original_obj != obj_str:
                modified = modified.replace(original_obj, obj_str)
                result['cleaned'] = True
        
        result['content'] = modified
        result['fields'] = list(set(cleaned_fields))
        
        return result
