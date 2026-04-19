"""
元数据验证器 - 检查文件中的元数据
用于验证元数据清理效果
"""

import os
import zipfile
import tempfile
import xml.etree.ElementTree as ET
import logging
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


logger = logging.getLogger(__name__)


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
    
    XMP_SENSITIVE_FIELDS = [
        'xmp_metadata_present',
        'dc:title',
        'dc:creator',
        'dc:description',
        'dc:subject',
        'pdf:Keywords',
        'pdf:Producer',
        'xmp:CreatorTool',
        'xmp:CreateDate',
        'xmp:ModifyDate',
        'photoshop:Author',
        'photoshop:City',
        'photoshop:State',
        'photoshop:Country',
        'exif:DateTimeOriginal',
        'exif:DateTimeDigitized',
        'exif:Make',
        'exif:Model',
        'exif:Software',
        'exif:Artist',
        'exif:UserComment',
        'exif:ImageDescription'
    ]
    
    def __init__(self):
        """初始化元数据验证器"""
        pass
    
    def _get_tag_name(self, ifd_name: str, tag_code: int) -> str:
        """
        安全获取标签名称 - 不使用空字典get
        
        Args:
            ifd_name: IFD名称 ('0th', 'Exif', 'GPS', etc.)
            tag_code: 标签代码
            
        Returns:
            标签名称或默认值
        """
        if not HAS_PIEXIF:
            return f'Unknown_{ifd_name}_{tag_code}'
        
        try:
            if ifd_name not in piexif.TAGS:
                logger.warning(f"IFD '{ifd_name}' 不存在于 piexif.TAGS 中")
                return f'Unknown_{ifd_name}_{tag_code}'
            
            ifd_tags = piexif.TAGS[ifd_name]
            
            if not isinstance(ifd_tags, dict):
                logger.warning(f"piexif.TAGS['{ifd_name}'] 不是字典类型")
                return f'Unknown_{ifd_name}_{tag_code}'
            
            if tag_code not in ifd_tags:
                return f'Unknown_{ifd_name}_{tag_code}'
            
            tag_info = ifd_tags[tag_code]
            
            if not isinstance(tag_info, dict):
                logger.warning(f"标签信息不是字典类型: ifd={ifd_name}, code={tag_code}")
                return f'Unknown_{ifd_name}_{tag_code}'
            
            if 'name' not in tag_info:
                logger.warning(f"标签信息缺少'name'字段: ifd={ifd_name}, code={tag_code}")
                return f'Unknown_{ifd_name}_{tag_code}'
            
            return tag_info['name']
            
        except Exception as e:
            logger.warning(f"获取标签名称时出错: ifd={ifd_name}, code={tag_code}, error={str(e)}")
            return f'Unknown_{ifd_name}_{tag_code}'
    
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
            logger.error(result['error'])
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
                        logger.debug(f"core.xml中发现敏感字段: {core_result['sensitive_fields']}")
                
                app_path = os.path.join(doc_props_dir, 'app.xml')
                if os.path.exists(app_path):
                    app_result = self._check_office_xml(app_path)
                    result['details']['app.xml'] = app_result
                    
                    if app_result['sensitive_fields']:
                        result['sensitive_fields_found'].extend(app_result['sensitive_fields'])
                        result['is_clean'] = False
                        logger.debug(f"app.xml中发现敏感字段: {app_result['sensitive_fields']}")
                
                custom_path = os.path.join(doc_props_dir, 'custom.xml')
                if os.path.exists(custom_path):
                    result['details']['custom.xml'] = {'exists': True, 'warning': 'custom.xml文件存在'}
                    result['is_clean'] = False
                    logger.warning("发现custom.xml文件")
            
            result['sensitive_fields_found'] = list(set(result['sensitive_fields_found']))
            
            if result['sensitive_fields_found']:
                logger.info(f"Office文件发现敏感字段: {result['sensitive_fields_found']}")
            else:
                logger.debug("Office文件未发现敏感字段")
            
        except Exception as e:
            result['error'] = f"验证时出错: {str(e)}"
            result['is_clean'] = False
            logger.error(f"验证Office文件时出错: {str(e)}")
        finally:
            import shutil
            shutil.rmtree(temp_dir, ignore_errors=True)
        
        return result
    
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
            
            def iter_elements(elem):
                tag_name = self._get_tag_local_name(elem.tag)
                if tag_name in self.SENSITIVE_OFFICE_FIELDS:
                    if elem.text and elem.text.strip():
                        result['sensitive_fields'].append(tag_name)
                        result['field_values'][tag_name] = elem.text.strip()
                
                for child in elem:
                    iter_elements(child)
            
            iter_elements(root)
                        
        except Exception as e:
            logger.warning(f"检查Office XML时出错: {str(e)}")
        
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
            'xmp_found': False,
            'gps_found': False,
            'is_clean': True,
            'details': {}
        }
        
        if not os.path.isfile(file_path):
            result['error'] = f"文件不存在: {file_path}"
            result['is_clean'] = False
            logger.error(result['error'])
            return result
        
        if not HAS_PYPDF2:
            result['error'] = "PyPDF2库未安装，无法验证PDF元数据"
            result['is_clean'] = False
            logger.warning(result['error'])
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
                            logger.debug(f"发现PDF文档信息字段: {field} = {str(value)[:50]}...")
            
            try:
                xmp_metadata = reader.xmp_metadata
                if xmp_metadata:
                    result['xmp_found'] = True
                    result['details']['xmp_metadata'] = 'XMP元数据存在'
                    result['is_clean'] = False
                    logger.warning("发现PDF XMP元数据")
            except Exception as e:
                logger.debug(f"检查XMP元数据时: {str(e)}")
            
            try:
                with open(file_path, 'rb') as f:
                    content = f.read()
                
                xmp_patterns = [
                    b'<x:xmpmeta',
                    b'<?xpacket',
                    b'xmlns:xmp=',
                    b'xmlns:dc=',
                    b'xmlns:pdf='
                ]
                
                for pattern in xmp_patterns:
                    if pattern in content:
                        result['xmp_found'] = True
                        result['details']['xmp_binary'] = f'二进制中发现XMP模式: {pattern}'
                        result['is_clean'] = False
                        logger.warning(f"在PDF二进制中发现XMP模式: {pattern}")
                        break
                        
            except Exception as e:
                logger.warning(f"检查二进制XMP时出错: {str(e)}")
            
            if result['sensitive_fields_found']:
                logger.info(f"PDF文件发现敏感字段: {result['sensitive_fields_found']}")
            if result['xmp_found']:
                logger.warning("PDF文件发现XMP元数据")
                    
        except Exception as e:
            result['error'] = f"验证PDF时出错: {str(e)}"
            logger.error(f"验证PDF时出错: {str(e)}")
        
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
            logger.error(result['error'])
            return result
        
        if not HAS_PIL:
            result['error'] = "PIL库未安装，无法验证图片元数据"
            logger.warning(result['error'])
            return result
        
        try:
            if HAS_PIEXIF:
                try:
                    exif_data = piexif.load(file_path)
                    
                    for ifd_name in ['0th', 'Exif']:
                        if ifd_name in exif_data:
                            ifd_dict = exif_data[ifd_name]
                            if ifd_dict and isinstance(ifd_dict, dict):
                                for tag_code, tag_value in ifd_dict.items():
                                    tag_name = self._get_tag_name(ifd_name, tag_code)
                                    
                                    if tag_name in self.SENSITIVE_EXIF_TAGS:
                                        if tag_value:
                                            result['sensitive_fields_found'].append(tag_name)
                                            result['details'][tag_name] = str(tag_value)
                                            result['is_clean'] = False
                                            logger.debug(f"发现EXIF字段: {tag_name}")
                            else:
                                logger.debug(f"{ifd_name} IFD为空或不是字典")
                        else:
                            logger.debug(f"{ifd_name} IFD不存在于EXIF数据中")
                    
                    if 'GPS' in exif_data:
                        gps_dict = exif_data['GPS']
                        if gps_dict and isinstance(gps_dict, dict):
                            gps_tags_found = []
                            for tag_code, tag_value in gps_dict.items():
                                tag_name = self._get_tag_name('GPS', tag_code)
                                
                                if tag_name in self.GPS_TAGS and tag_value:
                                    gps_tags_found.append(tag_name)
                                    result['details'][tag_name] = str(tag_value)
                            
                            if gps_tags_found:
                                result['gps_found'] = True
                                result['is_clean'] = False
                                logger.warning(f"发现GPS标签: {gps_tags_found}")
                        else:
                            logger.debug("GPS IFD为空或不是字典")
                    else:
                        logger.debug("GPS IFD不存在于EXIF数据中")
                            
                except Exception as e:
                    logger.warning(f"使用piexif验证图片时出错: {str(e)}")
            
            try:
                image = Image.open(file_path)
                info = image.info
                
                if 'exif' in info:
                    result['details']['exif_in_info'] = 'EXIF数据存在于image.info中'
                    logger.debug("在image.info中发现EXIF数据")
                    
                if 'comment' in info and info['comment']:
                    result['sensitive_fields_found'].append('comment')
                    result['details']['comment'] = str(info['comment'])
                    result['is_clean'] = False
                    logger.debug(f"发现图片注释: {str(info['comment'])[:50]}...")
                
                image.close()
                
            except Exception as e:
                logger.warning(f"使用PIL验证图片时出错: {str(e)}")
            
            if result['sensitive_fields_found']:
                logger.info(f"图片文件发现敏感字段: {result['sensitive_fields_found']}")
            if result['gps_found']:
                logger.warning("图片文件发现GPS数据")
            
        except Exception as e:
            result['error'] = f"验证图片时出错: {str(e)}"
            logger.error(f"验证图片时出错: {str(e)}")
        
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
        
        logger.info(f"验证文件: {file_path} (类型: {file_type})")
        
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
