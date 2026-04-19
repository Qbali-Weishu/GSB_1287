"""
Office文档元数据清理器
支持 .docx 和 .xlsx 文件
"""

import os
import zipfile
import shutil
import tempfile
import xml.etree.ElementTree as ET
from typing import List, Dict, Any, Set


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
        'format',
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
            'error': None
        }
        
        if not os.path.isfile(file_path):
            result['error'] = f"文件不存在: {file_path}"
            return result
        
        try:
            temp_dir = tempfile.mkdtemp()
            
            try:
                with zipfile.ZipFile(file_path, 'r') as zip_ref:
                    zip_ref.extractall(temp_dir)
                
                doc_props_dir = os.path.join(temp_dir, 'docProps')
                if os.path.exists(doc_props_dir):
                    clean_result = self._clean_docprops(doc_props_dir)
                    result['cleaned_fields'] = clean_result.get('cleaned_fields', [])
                
                custom_xml_result = self._clean_custom_xml(temp_dir)
                result['removed_custom_xml'] = custom_xml_result
                
                backup_path = f"{file_path}.tmp"
                shutil.move(file_path, backup_path)
                
                try:
                    self._recreate_zip(temp_dir, file_path)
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
            result['error'] = f"清理Office文件时出错: {str(e)}"
        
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
            'cleaned_fields': []
        }
        
        core_path = os.path.join(doc_props_dir, 'core.xml')
        if os.path.exists(core_path):
            core_cleaned = self._clean_core_xml(core_path)
            result['cleaned_fields'].extend(core_cleaned)
        
        app_path = os.path.join(doc_props_dir, 'app.xml')
        if os.path.exists(app_path):
            app_cleaned = self._clean_app_xml(app_path)
            result['cleaned_fields'].extend(app_cleaned)
        
        custom_path = os.path.join(doc_props_dir, 'custom.xml')
        if os.path.exists(custom_path):
            os.remove(custom_path)
            result['cleaned_fields'].append('custom_xml')
        
        return result
    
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
            
            for field in self.SENSITIVE_FIELDS_CORE:
                elements = root.findall(f'.//*[local-name()="{field}"]')
                for elem in elements:
                    if elem.text and elem.text.strip():
                        cleaned_fields.append(field)
                    elem.text = ''
            
            tree.write(file_path, encoding='UTF-8', xml_declaration=True)
            
        except Exception:
            pass
        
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
            
            for field in self.SENSITIVE_FIELDS_APP:
                elements = root.findall(f'.//*[local-name()="{field}"]')
                for elem in elements:
                    if elem.text and elem.text.strip():
                        cleaned_fields.append(field)
                    elem.text = ''
            
            heading_pairs = root.findall('.//*[local-name()="HeadingPairs"]')
            for elem in heading_pairs:
                cleaned_fields.append('HeadingPairs')
                elem.clear()
            
            titles_of_parts = root.findall('.//*[local-name()="TitlesOfParts"]')
            for elem in titles_of_parts:
                cleaned_fields.append('TitlesOfParts')
                elem.clear()
            
            tree.write(file_path, encoding='UTF-8', xml_declaration=True)
            
        except Exception:
            pass
        
        return cleaned_fields
    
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
