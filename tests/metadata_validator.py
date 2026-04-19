"""
元数据验证器 - 检查文件中的元数据
用于验证元数据清理效果
"""

import os
import zipfile
import tempfile
import xml.etree.ElementTree as ET
from typing import Dict, Any, List, Optional

try:
    from PyPDF2 import PdfReader
    HAS_PYPDF2 = True
except ImportError:
    HAS_PYPDF2 = False

try:
    from PIL import Image
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

try:
    import piexif
    HAS_PIEXIF = True
except ImportError:
    HAS_PIEXIF = False


class MetadataValidator:
    """元数据验证器"""
    
    SENSITIVE_OFFICE_FIELDS = [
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
        'characters',
        'charactersWithSpaces',
        'lines',
        'paragraphs',
        'pages',
        'words'
    ]
    
    SENSITIVE_PDF_FIELDS = [
        '/Title',
        '/Author',
        '/Subject',
        '/Keywords',
        '/Creator',
        '/Producer',
        '/CreationDate',
        '/ModDate'
    ]
    
    SENSITIVE_EXIF_TAGS = [
        'Artist',
        'Copyright',
        'DateTime',
        'DateTimeOriginal',
        'DateTimeDigitized',
        'Make',
        'Model',
        'Software',
        'HostComputer',
        'UserComment',
        'ImageDescription',
        'DocumentName',
        'PageName'
    ]
    
    GPS_TAGS = [
        'GPSLatitudeRef',
        'GPSLatitude',
        'GPSLongitudeRef',
        'GPSLongitude',
        'GPSAltitudeRef',
        'GPSAltitude',
        'GPSTimeStamp',
        'GPSDateStamp',
        'GPSProcessingMethod',
        'GPSAreaInformation'
    ]
    
    def __init__(self):
        """初始化元数据验证器"""
        pass
    
    def validate_office_file(self, file_path: str) -> Dict[str, Any]:
        """
        验证Office文件的元数据
        
        Args:
            file_path: 文件路径
            
        Returns:
            验证结果字典
        """
        result = {
            'file_path': file_path,
            'file_type': 'office',
            'sensitive_fields_found': [],
            'gps_found': False,
            'is_clean': True,
            'details': {}
        }
        
        if not os.path.isfile(file_path):
            result['error'] = f"文件不存在: {file_path}"
            result['is_clean'] = False
            return result
        
        temp_dir = tempfile.mkdtemp()
        
        try:
            with zipfile.ZipFile(file_path, 'r') as zip_ref:
                zip_ref.extractall(temp_dir)
            
            doc_props_dir = os.path.join(temp_dir, 'docProps')
            if os.path.exists(doc_props_dir):
                core_path = os.path.join(doc_props_dir, 'core.xml')
                if os.path.exists(core_path):
                    core_result = self._check_office_xml(core_path)
                    result['details']['core.xml'] = core_result
                    
                    if core_result['sensitive_fields']:
                        result['sensitive_fields_found'].extend(core_result['sensitive_fields'])
                        result['is_clean'] = False
                
                app_path = os.path.join(doc_props_dir, 'app.xml')
                if os.path.exists(app_path):
                    app_result = self._check_office_xml(app_path)
                    result['details']['app.xml'] = app_result
                    
                    if app_result['sensitive_fields']:
                        result['sensitive_fields_found'].extend(app_result['sensitive_fields'])
                        result['is_clean'] = False
                
                custom_path = os.path.join(doc_props_dir, 'custom.xml')
                if os.path.exists(custom_path):
                    result['details']['custom.xml'] = {'exists': True, 'warning': 'custom.xml文件存在'}
                    result['is_clean'] = False
            
            result['sensitive_fields_found'] = list(set(result['sensitive_fields_found']))
            
        except Exception as e:
            result['error'] = f"验证时出错: {str(e)}"
            result['is_clean'] = False
        finally:
            import shutil
            shutil.rmtree(temp_dir, ignore_errors=True)
        
        return result
    
    def _check_office_xml(self, xml_path: str) -> Dict[str, Any]:
        """
        检查Office XML文件中的敏感字段
        
        Args:
            xml_path: XML文件路径
            
        Returns:
            检查结果
        """
        result = {
            'sensitive_fields': [],
            'field_values': {}
        }
        
        try:
            tree = ET.parse(xml_path)
            root = tree.getroot()
            
            for field in self.SENSITIVE_OFFICE_FIELDS:
                elements = root.findall(f'.//*[local-name()="{field}"]')
                for elem in elements:
                    if elem.text and elem.text.strip():
                        result['sensitive_fields'].append(field)
                        result['field_values'][field] = elem.text.strip()
                        
        except Exception:
            pass
        
        return result
    
    def validate_pdf_file(self, file_path: str) -> Dict[str, Any]:
        """
        验证PDF文件的元数据
        
        Args:
            file_path: 文件路径
            
        Returns:
            验证结果字典
        """
        result = {
            'file_path': file_path,
            'file_type': 'pdf',
            'sensitive_fields_found': [],
            'gps_found': False,
            'is_clean': True,
            'details': {}
        }
        
        if not os.path.isfile(file_path):
            result['error'] = f"文件不存在: {file_path}"
            result['is_clean'] = False
            return result
        
        if not HAS_PYPDF2:
            result['error'] = "PyPDF2库未安装，无法验证PDF元数据"
            return result
        
        try:
            reader = PdfReader(file_path)
            info = reader.metadata
            
            if info:
                for field in self.SENSITIVE_PDF_FIELDS:
                    if field in info:
                        value = info[field]
                        if value and str(value).strip():
                            result['sensitive_fields_found'].append(field)
                            result['details'][field] = str(value)
                            result['is_clean'] = False
            
            try:
                xmp_metadata = reader.xmp_metadata
                if xmp_metadata:
                    result['details']['xmp_metadata'] = '存在XMP元数据'
            except Exception:
                pass
                
        except Exception as e:
            result['error'] = f"验证PDF时出错: {str(e)}"
        
        return result
    
    def validate_image_file(self, file_path: str) -> Dict[str, Any]:
        """
        验证图片文件的元数据
        
        Args:
            file_path: 文件路径
            
        Returns:
            验证结果字典
        """
        result = {
            'file_path': file_path,
            'file_type': 'image',
            'sensitive_fields_found': [],
            'gps_found': False,
            'is_clean': True,
            'details': {}
        }
        
        if not os.path.isfile(file_path):
            result['error'] = f"文件不存在: {file_path}"
            result['is_clean'] = False
            return result
        
        if not HAS_PIL:
            result['error'] = "PIL库未安装，无法验证图片元数据"
            return result
        
        try:
            if HAS_PIEXIF:
                try:
                    exif_data = piexif.load(file_path)
                    
                    for ifd_name in ['0th', 'Exif']:
                        if ifd_name in exif_data and exif_data[ifd_name]:
                            for tag_code, tag_value in exif_data[ifd_name].items():
                                tag_name = piexif.TAGS[ifd_name].get(tag_code, {}).get('name', f'Unknown_{tag_code}')
                                
                                if tag_name in self.SENSITIVE_EXIF_TAGS:
                                    if tag_value:
                                        result['sensitive_fields_found'].append(tag_name)
                                        result['details'][tag_name] = str(tag_value)
                                        result['is_clean'] = False
                    
                    if 'GPS' in exif_data and exif_data['GPS']:
                        gps_tags_found = []
                        for tag_code, tag_value in exif_data['GPS'].items():
                            tag_name = piexif.TAGS['GPS'].get(tag_code, {}).get('name', f'Unknown_GPS_{tag_code}')
                            
                            if tag_name in self.GPS_TAGS and tag_value:
                                gps_tags_found.append(tag_name)
                                result['details'][tag_name] = str(tag_value)
                        
                        if gps_tags_found:
                            result['gps_found'] = True
                            result['is_clean'] = False
                            
                except Exception:
                    pass
            
            image = Image.open(file_path)
            info = image.info
            
            if 'exif' in info:
                result['details']['exif_in_info'] = 'EXIF数据存在于image.info中'
                
            if 'comment' in info and info['comment']:
                result['sensitive_fields_found'].append('comment')
                result['details']['comment'] = str(info['comment'])
                result['is_clean'] = False
            
            image.close()
            
        except Exception as e:
            result['error'] = f"验证图片时出错: {str(e)}"
        
        return result
    
    def validate_file(self, file_path: str, file_type: str = None) -> Dict[str, Any]:
        """
        验证任意文件的元数据
        
        Args:
            file_path: 文件路径
            file_type: 文件类型（可选，自动检测）
            
        Returns:
            验证结果字典
        """
        if not file_type:
            file_type = self._detect_file_type(file_path)
        
        if file_type == 'office':
            return self.validate_office_file(file_path)
        elif file_type == 'pdf':
            return self.validate_pdf_file(file_path)
        elif file_type == 'image':
            return self.validate_image_file(file_path)
        else:
            return {
                'file_path': file_path,
                'file_type': 'unknown',
                'error': f"不支持的文件类型: {file_type}",
                'is_clean': False
            }
    
    def _detect_file_type(self, file_path: str) -> str:
        """
        检测文件类型
        
        Args:
            file_path: 文件路径
            
        Returns:
            文件类型
        """
        ext = os.path.splitext(file_path)[1].lower()
        
        if ext in ['.docx', '.xlsx']:
            return 'office'
        elif ext == '.pdf':
            return 'pdf'
        elif ext in ['.jpg', '.jpeg']:
            return 'image'
        else:
            return 'unknown'
