"""
Office文档元数据清理器
支持 .docx 和 .xlsx 文件
"""

import os
import zipfile
import shutil
import tempfile
import xml.etree.ElementTree as ET
import logging
from typing import List, Dict, Any, Set


logger = logging.getLogger(__name__)


class OfficeCleaner:
    """Office文档元数据清理器"""
    
    OFFICE_NAMESPACES = {
        'cp': 'http://schemas.openxmlformats.org/package/2006/metadata/core-properties',
        'dc': 'http://purl.org/dc/elements/1.1/',
        'dcterms': 'http://purl.org/dc/terms/',
        'dcmitype': 'http://purl.org/dc/dcmitype/',
        'xsi': 'http://www.w3.org/2001/XMLSchema-instance',
        'vt': 'http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes',
        'xml': 'http://www.w3.org/XML/1998/namespace'
    }
    
    SENSITIVE_FIELDS_CORE = [
        'creator',
        'lastModifiedBy',
        'created',
        'modified',
        'title',
        'subject',
        'description',
        'keywords',
        'category',
        'contentStatus',
        'revision',
        'lastPrinted',
        'author',
        'comment'
    ]
    
    SENSITIVE_FIELDS_APP = [
        'company',
        'manager',
        'characters',
        'charactersWithSpaces',
        'lines',
        'paragraphs',
        'pages',
        'words',
        'slides',
        'notes',
        'hiddenSlides',
        'clips',
        'template',
        'application',
        'appVersion',
        'docSecurity',
        'scaleCrop',
        'linksUpToDate',
        'sharedDoc',
        'hyperlinkBase',
        'totalTime'
    ]
    
    CUSTOM_PROPERTIES_CONTENT_TYPE = 'application/vnd.openxmlformats-officedocument.custom-properties'
    
    THUMBNAIL_PATTERNS = [
        'thumbnail',
        'Thumbnail',
        'thumbnail.jpeg',
        'thumbnail.jpg',
        'thumbnail.png',
        'docProps/thumbnail'
    ]
    
    def _get_tag_local_name(self, tag: str) -> str:
        """
        获取XML标签的本地名称（去除命名空间）
        
        Args:
            tag: 完整标签名（如 {http://purl.org/dc/elements/1.1/}creator）
            
        Returns:
            本地名称（如 creator）
        """
        if '}' in tag:
            return tag.split('}')[1]
        return tag
    
    def __init__(self):
        """初始化Office清理器"""
        pass
    
    def clean(self, file_path: str) -> Dict[str, Any]:
        """
        清理Office文档的元数据
        
        Args:
            file_path: 文件路径
            
        Returns:
            包含清理结果的字典
        """
        result = {
            'success': False,
            'file_path': file_path,
            'cleaned_fields': [],
            'removed_custom_xml': False,
            'removed_custom_properties': False,
            'removed_thumbnail': False,
            'removed_content_types_entries': 0,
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
            
            try:
                with zipfile.ZipFile(file_path, 'r') as zip_ref:
                    zip_ref.extractall(temp_dir)
                
                doc_props_dir = os.path.join(temp_dir, 'docProps')
                if os.path.exists(doc_props_dir):
                    clean_result = self._clean_docprops(doc_props_dir)
                    result['cleaned_fields'] = clean_result.get('cleaned_fields', [])
                    result['removed_thumbnail'] = clean_result.get('removed_thumbnail', False)
                else:
                    logger.debug(f"未找到docProps目录: {doc_props_dir}")
                
                content_types_path = os.path.join(temp_dir, '[Content_Types].xml')
                if os.path.exists(content_types_path):
                    ct_result = self._clean_content_types(content_types_path)
                    result['removed_content_types_entries'] = ct_result.get('removed', 0)
                    if ct_result.get('removed', 0) > 0:
                        result['removed_custom_properties'] = True
                else:
                    logger.warning(f"未找到[Content_Types].xml: {content_types_path}")
                
                custom_xml_result = self._clean_custom_xml(temp_dir)
                result['removed_custom_xml'] = custom_xml_result
                
                backup_path = f"{file_path}.tmp"
                shutil.move(file_path, backup_path)
                
                try:
                    self._recreate_zip(temp_dir, file_path)
                    if os.path.exists(backup_path):
                        os.remove(backup_path)
                    
                    cleaned_size = os.path.getsize(file_path)
                    result['cleaned_size'] = cleaned_size
                    
                    result['success'] = True
                    
                    if result['cleaned_fields'] or result['removed_thumbnail'] or result['removed_custom_xml']:
                        logger.info(f"Office文档清理完成: {file_path}")
                        if result['cleaned_fields']:
                            logger.info(f"  已清理字段: {len(result['cleaned_fields'])} 个")
                        if result['removed_thumbnail']:
                            logger.info(f"  已移除缩略图")
                        if result['removed_custom_xml']:
                            logger.info(f"  已移除自定义XML")
                        
                except Exception as e:
                    if os.path.exists(backup_path):
                        shutil.move(backup_path, file_path)
                    result['error'] = str(e)
                    logger.error(f"重新创建ZIP失败: {str(e)}")
                
            finally:
                shutil.rmtree(temp_dir, ignore_errors=True)
                
        except Exception as e:
            result['error'] = f"清理Office文件时出错: {str(e)}"
            logger.error(result['error'])
        
        return result
    
    def _clean_docprops(self, doc_props_dir: str) -> Dict[str, Any]:
        """
        清理docProps目录中的元数据
        
        Args:
            doc_props_dir: docProps目录路径
            
        Returns:
            清理结果字典
        """
        result = {
            'cleaned_fields': [],
            'removed_thumbnail': False
        }
        
        core_path = os.path.join(doc_props_dir, 'core.xml')
        if os.path.exists(core_path):
            core_cleaned = self._clean_core_xml(core_path)
            result['cleaned_fields'].extend(core_cleaned)
        else:
            logger.warning(f"未找到core.xml: {core_path}")
        
        app_path = os.path.join(doc_props_dir, 'app.xml')
        if os.path.exists(app_path):
            app_cleaned = self._clean_app_xml(app_path)
            result['cleaned_fields'].extend(app_cleaned)
        else:
            logger.warning(f"未找到app.xml: {app_path}")
        
        custom_path = os.path.join(doc_props_dir, 'custom.xml')
        if os.path.exists(custom_path):
            os.remove(custom_path)
            result['cleaned_fields'].append('custom_xml')
            logger.info("已删除custom.xml")
        else:
            logger.debug("未找到custom.xml")
        
        thumbnail_removed = self._remove_thumbnail(doc_props_dir)
        result['removed_thumbnail'] = thumbnail_removed
        
        return result
    
    def _remove_thumbnail(self, doc_props_dir: str) -> bool:
        """
        检查并移除缩略图文件
        
        Args:
            doc_props_dir: docProps目录路径
            
        Returns:
            是否移除了缩略图
        """
        removed = False
        
        for filename in os.listdir(doc_props_dir):
            lower_name = filename.lower()
            
            for pattern in self.THUMBNAIL_PATTERNS:
                if pattern.lower() in lower_name:
                    file_path = os.path.join(doc_props_dir, filename)
                    if os.path.isfile(file_path):
                        try:
                            os.remove(file_path)
                            removed = True
                            logger.info(f"已移除缩略图: {filename}")
                        except Exception as e:
                            logger.warning(f"移除缩略图失败 {filename}: {str(e)}")
                    break
        
        return removed
    
    def _clean_core_xml(self, file_path: str) -> List[str]:
        """
        清理core.xml中的元数据
        
        Args:
            file_path: core.xml文件路径
            
        Returns:
            清理的字段列表
        """
        cleaned_fields = []
        
        try:
            tree = ET.parse(file_path)
            root = tree.getroot()
            
            for namespace in self.OFFICE_NAMESPACES:
                ET.register_namespace(namespace, self.OFFICE_NAMESPACES[namespace])
            
            def iter_and_clean(elem):
                tag_name = self._get_tag_local_name(elem.tag)
                
                if tag_name in self.SENSITIVE_FIELDS_CORE:
                    if elem.text and elem.text.strip():
                        cleaned_fields.append(tag_name)
                    elem.text = ''
                
                for child in elem:
                    iter_and_clean(child)
            
            iter_and_clean(root)
            
            tree.write(file_path, encoding='UTF-8', xml_declaration=True)
            
            if cleaned_fields:
                logger.info(f"已清理core.xml中的 {len(cleaned_fields)} 个字段")
            
        except Exception as e:
            logger.warning(f"清理core.xml时出错: {str(e)}")
        
        return cleaned_fields
    
    def _clean_app_xml(self, file_path: str) -> List[str]:
        """
        清理app.xml中的元数据
        
        Args:
            file_path: app.xml文件路径
            
        Returns:
            清理的字段列表
        """
        cleaned_fields = []
        
        try:
            tree = ET.parse(file_path)
            root = tree.getroot()
            
            for namespace in self.OFFICE_NAMESPACES:
                ET.register_namespace(namespace, self.OFFICE_NAMESPACES[namespace])
            
            def iter_and_clean(elem):
                tag_name = self._get_tag_local_name(elem.tag)
                
                if tag_name in self.SENSITIVE_FIELDS_APP:
                    if elem.text and elem.text.strip():
                        cleaned_fields.append(tag_name)
                    elem.text = ''
                elif tag_name == 'HeadingPairs':
                    cleaned_fields.append('HeadingPairs')
                    elem.clear()
                elif tag_name == 'TitlesOfParts':
                    cleaned_fields.append('TitlesOfParts')
                    elem.clear()
                
                for child in elem:
                    iter_and_clean(child)
            
            iter_and_clean(root)
            
            tree.write(file_path, encoding='UTF-8', xml_declaration=True)
            
            if cleaned_fields:
                logger.info(f"已清理app.xml中的 {len(cleaned_fields)} 个字段")
            
        except Exception as e:
            logger.warning(f"清理app.xml时出错: {str(e)}")
        
        return cleaned_fields
    
    def _clean_content_types(self, file_path: str) -> Dict[str, Any]:
        """
        清理[Content_Types].xml中的custom-properties条目（只删这个，不碰标准条目）
        
        Args:
            file_path: [Content_Types].xml文件路径
            
        Returns:
            包含清理结果的字典
        """
        result = {
            'removed': 0
        }
        
        try:
            tree = ET.parse(file_path)
            root = tree.getroot()
            
            elements_to_remove = []
            
            for elem in root.findall('.//*'):
                if 'ContentType' in elem.attrib:
                    content_type = elem.attrib['ContentType']
                    
                    if self.CUSTOM_PROPERTIES_CONTENT_TYPE in content_type:
                        elements_to_remove.append(elem)
                        logger.warning(f"发现敏感Content-Type: {content_type}")
            
            for elem in elements_to_remove:
                root.remove(elem)
                result['removed'] += 1
            
            if result['removed'] > 0:
                tree.write(file_path, encoding='UTF-8', xml_declaration=True)
                logger.info(f"已从[Content_Types].xml移除 {result['removed']} 个custom-properties条目")
            
        except Exception as e:
            logger.warning(f"清理[Content_Types].xml时出错: {str(e)}")
        
        return result
    
    def _clean_custom_xml(self, temp_dir: str) -> bool:
        """
        清理自定义XML文件
        
        Args:
            temp_dir: 临时目录路径
            
        Returns:
            是否删除了自定义XML
        """
        custom_xml_dir = os.path.join(temp_dir, 'customXml')
        if os.path.exists(custom_xml_dir):
            shutil.rmtree(custom_xml_dir, ignore_errors=True)
            logger.info("已删除customXml目录")
            return True
        return False
    
    def _recreate_zip(self, source_dir: str, output_path: str) -> None:
        """
        重新创建ZIP文件
        
        Args:
            source_dir: 源目录
            output_path: 输出文件路径
        """
        with zipfile.ZipFile(output_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
            for root, dirs, files in os.walk(source_dir):
                for file in files:
                    file_path = os.path.join(root, file)
                    arcname = os.path.relpath(file_path, source_dir)
                    zipf.write(file_path, arcname)
