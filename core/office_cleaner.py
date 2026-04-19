"""
Office文档元数据清理器
支持 .docx 和 .xlsx 文件
"""

import os
import zipfile
import shutil
import tempfile
import xml.etree.ElementTree as ET
from typing import List, Dict, Any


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
    
    SENSITIVE_FIELDS = [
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
        'comment',
        'company',
        'manager',
        'hyperlinks',
        'characters',
        'charactersWithSpaces',
        'lines',
        'paragraphs',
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
        'titleParts',
        'headingPairs',
        'company',
        'manager',
        'presFormat',
        'cols',
        'rows',
        'totalTime',
        'pages',
        'words'
    ]
    
    def __init__(self):
        """初始化Office清理器"""
        pass
    
    def clean(self, file_path: str) -> bool:
        """
        清理Office文档的元数据
        
        Args:
            file_path: 文件路径
            
        Returns:
            是否清理成功
        """
        if not os.path.isfile(file_path):
            return False
        
        try:
            temp_dir = tempfile.mkdtemp()
            
            try:
                with zipfile.ZipFile(file_path, 'r') as zip_ref:
                    zip_ref.extractall(temp_dir)
                
                doc_props_dir = os.path.join(temp_dir, 'docProps')
                if os.path.exists(doc_props_dir):
                    self._clean_docprops(doc_props_dir)
                
                self._clean_rels(temp_dir)
                self._clean_custom_xml(temp_dir)
                
                backup_path = f"{file_path}.tmp"
                shutil.move(file_path, backup_path)
                
                try:
                    self._recreate_zip(temp_dir, file_path)
                    os.remove(backup_path)
                except Exception as e:
                    if os.path.exists(backup_path):
                        shutil.move(backup_path, file_path)
                    raise e
                
                return True
                
            finally:
                shutil.rmtree(temp_dir, ignore_errors=True)
                
        except Exception as e:
            print(f"清理Office文件时出错: {file_path}, 错误: {str(e)}")
            return False
    
    def _clean_docprops(self, doc_props_dir: str) -> None:
        """
        清理docProps目录中的元数据
        
        Args:
            doc_props_dir: docProps目录路径
        """
        core_path = os.path.join(doc_props_dir, 'core.xml')
        if os.path.exists(core_path):
            self._clean_core_xml(core_path)
        
        app_path = os.path.join(doc_props_dir, 'app.xml')
        if os.path.exists(app_path):
            self._clean_app_xml(app_path)
        
        custom_path = os.path.join(doc_props_dir, 'custom.xml')
        if os.path.exists(custom_path):
            os.remove(custom_path)
    
    def _clean_core_xml(self, file_path: str) -> None:
        """
        清理core.xml中的元数据
        
        Args:
            file_path: core.xml文件路径
        """
        tree = ET.parse(file_path)
        root = tree.getroot()
        
        for namespace in self.OFFICE_NAMESPACES:
            ET.register_namespace(namespace, self.OFFICE_NAMESPACES[namespace])
        
        for field in self.SENSITIVE_FIELDS:
            elements = root.findall(f'.//*[local-name()="{field}"]')
            for elem in elements:
                elem.text = ''
        
        tree.write(file_path, encoding='UTF-8', xml_declaration=True)
    
    def _clean_app_xml(self, file_path: str) -> None:
        """
        清理app.xml中的元数据
        
        Args:
            file_path: app.xml文件路径
        """
        tree = ET.parse(file_path)
        root = tree.getroot()
        
        for namespace in self.OFFICE_NAMESPACES:
            ET.register_namespace(namespace, self.OFFICE_NAMESPACES[namespace])
        
        for field in self.SENSITIVE_FIELDS:
            elements = root.findall(f'.//*[local-name()="{field}"]')
            for elem in elements:
                if 'company' in field.lower():
                    continue
                elem.text = ''
        
        heading_pairs = root.findall('.//*[local-name()="HeadingPairs"]')
        for elem in heading_pairs:
            elem.clear()
        
        titles_of_parts = root.findall('.//*[local-name()="TitlesOfParts"]')
        for elem in titles_of_parts:
            elem.clear()
        
        tree.write(file_path, encoding='UTF-8', xml_declaration=True)
    
    def _clean_rels(self, temp_dir: str) -> None:
        """
        清理关系文件中的潜在敏感信息
        
        Args:
            temp_dir: 临时目录路径
        """
        rels_dir = os.path.join(temp_dir, '_rels')
        if not os.path.exists(rels_dir):
            return
        
        for root, dirs, files in os.walk(temp_dir):
            for filename in files:
                if filename.endswith('.rels'):
                    rels_path = os.path.join(root, filename)
                    try:
                        tree = ET.parse(rels_path)
                        tree.write(rels_path, encoding='UTF-8', xml_declaration=True)
                    except Exception:
                        pass
    
    def _clean_custom_xml(self, temp_dir: str) -> None:
        """
        清理自定义XML文件
        
        Args:
            temp_dir: 临时目录路径
        """
        custom_xml_dir = os.path.join(temp_dir, 'customXml')
        if os.path.exists(custom_xml_dir):
            shutil.rmtree(custom_xml_dir, ignore_errors=True)
    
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
