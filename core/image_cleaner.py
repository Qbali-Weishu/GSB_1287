"""
图片文件元数据清理器 - 使用PIL彻底清除版本
支持 .jpg 和 .jpeg 文件
"""

import os
import tempfile
import shutil
import logging
from typing import Dict, Any, List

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


class ImageCleaner:
    """图片文件元数据清理器"""
    
    SENSITIVE_EXIF_TAGS = {
        '0th': [
            'Artist',
            'Copyright',
            'DateTime',
            'ImageDescription',
            'DocumentName',
            'PageName',
            'HostComputer',
            'Software',
            'Make',
            'Model'
        ],
        'Exif': [
            'DateTimeOriginal',
            'DateTimeDigitized',
            'SubSecTime',
            'SubSecTimeOriginal',
            'SubSecTimeDigitized',
            'Make',
            'Model',
            'Software',
            'ImageUniqueID',
            'CameraOwnerName',
            'BodySerialNumber',
            'LensSpecification',
            'LensMake',
            'LensModel',
            'LensSerialNumber',
            'UserComment',
            'MakerNote'
        ]
    }
    
    GPS_TAGS = [
        'GPSVersionID',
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
        """初始化图片清理器"""
        if not HAS_PIL:
            raise ImportError("PIL库未安装，请运行: pip install Pillow")
    
    def clean(self, file_path: str) -> Dict[str, Any]:
        """
        清理图片文件的元数据
        
        Args:
            file_path: 文件路径
            
        Returns:
            包含清理结果的字典
        """
        result = {
            'success': False,
            'file_path': file_path,
            'cleaned_fields': [],
            'removed_gps': False,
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
            
            exif_info = self._inspect_exif(file_path)
            result['cleaned_fields'] = exif_info.get('fields', [])
            result['removed_gps'] = exif_info.get('has_gps', False)
            
            temp_dir = tempfile.mkdtemp()
            temp_output = os.path.join(temp_dir, 'cleaned.jpg')
            
            try:
                self._clean_with_pil(file_path, temp_output)
                
                if os.path.exists(temp_output) and os.path.getsize(temp_output) > 0:
                    backup_path = f"{file_path}.tmp"
                    shutil.move(file_path, backup_path)
                    
                    try:
                        shutil.move(temp_output, file_path)
                        if os.path.exists(backup_path):
                            os.remove(backup_path)
                        
                        cleaned_size = os.path.getsize(file_path)
                        result['cleaned_size'] = cleaned_size
                        
                        result['success'] = True
                        
                        if result['cleaned_fields'] or result['removed_gps']:
                            logger.info(f"图片清理完成: {file_path}")
                            if result['cleaned_fields']:
                                logger.info(f"  已清理字段: {len(result['cleaned_fields'])} 个")
                            if result['removed_gps']:
                                logger.info(f"  已移除GPS数据")
                            
                    except Exception as e:
                        if os.path.exists(backup_path):
                            shutil.move(backup_path, file_path)
                        result['error'] = str(e)
                        logger.error(f"替换图片文件失败: {str(e)}")
                else:
                    result['error'] = "清理后的图片文件为空或不存在"
                    logger.error(result['error'])
                
            finally:
                shutil.rmtree(temp_dir, ignore_errors=True)
                
        except Exception as e:
            result['error'] = f"清理图片文件时出错: {str(e)}"
            logger.error(result['error'])
        
        return result
    
    def _inspect_exif(self, file_path: str) -> Dict[str, Any]:
        """
        检查图片的EXIF数据（用于报告，不用于清理）
        
        Args:
            file_path: 文件路径
            
        Returns:
            包含EXIF信息的字典
        """
        result = {
            'fields': [],
            'has_gps': False
        }
        
        if not HAS_PIEXIF:
            return result
        
        try:
            exif_data = piexif.load(file_path)
            
            if exif_data is None:
                return result
            
            fields = []
            has_gps = False
            
            for ifd_name in ['0th', 'Exif']:
                if ifd_name in exif_data:
                    ifd_dict = exif_data[ifd_name]
                    if ifd_dict is not None and isinstance(ifd_dict, dict) and len(ifd_dict) > 0:
                        sensitive_tags = self.SENSITIVE_EXIF_TAGS.get(ifd_name, [])
                        
                        for tag_code in ifd_dict.keys():
                            tag_name = self._get_tag_name_safe(ifd_name, tag_code)
                            
                            if tag_name in sensitive_tags:
                                fields.append(tag_name)
            
            if 'GPS' in exif_data:
                gps_dict = exif_data['GPS']
                if gps_dict is not None and isinstance(gps_dict, dict) and len(gps_dict) > 0:
                    has_gps = True
                    
                    for tag_code in gps_dict.keys():
                        tag_name = self._get_tag_name_safe('GPS', tag_code)
                        if tag_name in self.GPS_TAGS:
                            fields.append(tag_name)
            
            result['fields'] = list(set(fields))
            result['has_gps'] = has_gps
            
        except Exception as e:
            logger.warning(f"检查EXIF时出错: {str(e)}")
        
        return result
    
    def _get_tag_name_safe(self, ifd_name: str, tag_code: int) -> str:
        """
        安全获取标签名称
        
        Args:
            ifd_name: IFD名称
            tag_code: 标签代码
            
        Returns:
            标签名称
        """
        if not HAS_PIEXIF:
            return f'Unknown_{ifd_name}_{tag_code}'
        
        try:
            if ifd_name not in piexif.TAGS:
                return f'Unknown_{ifd_name}_{tag_code}'
            
            ifd_tags = piexif.TAGS[ifd_name]
            if ifd_tags is None or not isinstance(ifd_tags, dict):
                return f'Unknown_{ifd_name}_{tag_code}'
            
            if tag_code not in ifd_tags:
                return f'Unknown_{ifd_name}_{tag_code}'
            
            tag_info = ifd_tags[tag_code]
            if tag_info is not None and isinstance(tag_info, dict) and 'name' in tag_info:
                return tag_info['name']
            
            return f'Unknown_{ifd_name}_{tag_code}'
            
        except Exception:
            return f'Unknown_{ifd_name}_{tag_code}'
    
    def _clean_with_pil(self, input_path: str, output_path: str) -> None:
        """
        使用PIL彻底清除EXIF数据
        
        Args:
            input_path: 输入文件路径
            output_path: 输出文件路径
        """
        image = Image.open(input_path)
        
        original_mode = image.mode
        data = list(image.getdata())
        
        if image.mode == 'RGBA':
            image = image.convert('RGB')
        
        new_image = Image.new(image.mode, image.size)
        new_image.putdata(data)
        
        new_image.save(
            output_path,
            format='JPEG',
            quality=95,
            optimize=False
        )
        
        image.close()
        new_image.close()
        
        logger.debug(f"使用PIL彻底清除EXIF: {input_path}")
