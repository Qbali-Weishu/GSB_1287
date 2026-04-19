"""
图片文件元数据清理器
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
            'ExposureTime',
            'FNumber',
            'ExposureProgram',
            'ISOSpeedRatings',
            'SensitivityType',
            'ExposureBiasValue',
            'MaxApertureValue',
            'SubjectDistance',
            'MeteringMode',
            'LightSource',
            'Flash',
            'FocalLength',
            'FlashEnergy',
            'FocalPlaneXResolution',
            'FocalPlaneYResolution',
            'FocalPlaneResolutionUnit',
            'SubjectLocation',
            'ExposureIndex',
            'SensingMethod',
            'FileSource',
            'SceneType',
            'CustomRendered',
            'ExposureMode',
            'WhiteBalance',
            'DigitalZoomRatio',
            'FocalLengthIn35mmFilm',
            'SceneCaptureType',
            'GainControl',
            'Contrast',
            'Saturation',
            'Sharpness',
            'SubjectDistanceRange',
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
        'GPSSatellites',
        'GPSStatus',
        'GPSMeasureMode',
        'GPSDOP',
        'GPSSpeedRef',
        'GPSSpeed',
        'GPSTrackRef',
        'GPSTrack',
        'GPSImgDirectionRef',
        'GPSImgDirection',
        'GPSMapDatum',
        'GPSDestLatitudeRef',
        'GPSDestLatitude',
        'GPSDestLongitudeRef',
        'GPSDestLongitude',
        'GPSDestBearingRef',
        'GPSDestBearing',
        'GPSDestDistanceRef',
        'GPSDestDistance',
        'GPSProcessingMethod',
        'GPSAreaInformation',
        'GPSDateStamp',
        'GPSDifferential',
        'GPSHPositioningError'
    ]
    
    def __init__(self):
        """初始化图片清理器"""
        if not HAS_PIL:
            raise ImportError("PIL库未安装，请运行: pip install Pillow")
    
    def _get_tag_name(self, ifd_name: str, tag_code: int) -> str:
        """
        安全获取标签名称
        
        Args:
            ifd_name: IFD名称 ('0th', 'Exif', 'GPS', etc.)
            tag_code: 标签代码
            
        Returns:
            标签名称或默认值
        """
        if HAS_PIEXIF:
            try:
                if ifd_name in piexif.TAGS:
                    ifd_tags = piexif.TAGS[ifd_name]
                    if tag_code in ifd_tags:
                        tag_info = ifd_tags[tag_code]
                        if isinstance(tag_info, dict) and 'name' in tag_info:
                            return tag_info['name']
            except Exception as e:
                logger.warning(f"获取标签名称时出错: ifd={ifd_name}, code={tag_code}, error={str(e)}")
        
        return f'Unknown_{ifd_name}_{tag_code}'
    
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
            'error': None
        }
        
        if not os.path.isfile(file_path):
            result['error'] = f"文件不存在: {file_path}"
            logger.error(result['error'])
            return result
        
        try:
            temp_dir = tempfile.mkdtemp()
            temp_output = os.path.join(temp_dir, 'cleaned.jpg')
            
            try:
                if HAS_PIEXIF:
                    clean_result = self._clean_with_piexif(file_path, temp_output)
                    result['cleaned_fields'] = clean_result.get('cleaned_fields', [])
                    result['removed_gps'] = clean_result.get('removed_gps', False)
                else:
                    self._clean_with_pil(file_path, temp_output)
                    result['cleaned_fields'] = ['all_exif']
                
                if os.path.exists(temp_output):
                    backup_path = f"{file_path}.tmp"
                    shutil.move(file_path, backup_path)
                    
                    try:
                        shutil.move(temp_output, file_path)
                        if os.path.exists(backup_path):
                            os.remove(backup_path)
                        result['success'] = True
                        logger.info(f"成功清理图片: {file_path}")
                    except Exception as e:
                        if os.path.exists(backup_path):
                            shutil.move(backup_path, file_path)
                        result['error'] = str(e)
                        logger.error(f"替换图片文件失败: {str(e)}")
                
            finally:
                shutil.rmtree(temp_dir, ignore_errors=True)
                
        except Exception as e:
            result['error'] = f"清理图片文件时出错: {str(e)}"
            logger.error(result['error'])
        
        return result
    
    def _clean_with_piexif(self, input_path: str, output_path: str) -> Dict[str, Any]:
        """
        使用piexif清理EXIF数据
        
        Args:
            input_path: 输入文件路径
            output_path: 输出文件路径
            
        Returns:
            清理结果字典
        """
        result = {
            'cleaned_fields': [],
            'removed_gps': False
        }
        
        if not HAS_PIEXIF:
            logger.warning("piexif未安装，使用PIL后备方案")
            self._clean_with_pil(input_path, output_path)
            result['cleaned_fields'] = ['all_exif_fallback']
            return result
        
        try:
            exif_data = piexif.load(input_path)
            
            for ifd_name in ['0th', 'Exif']:
                if ifd_name in exif_data:
                    ifd_dict = exif_data[ifd_name]
                    if ifd_dict and isinstance(ifd_dict, dict):
                        sensitive_tags = self.SENSITIVE_EXIF_TAGS.get(ifd_name, [])
                        
                        for tag_code in list(ifd_dict.keys()):
                            tag_name = self._get_tag_name(ifd_name, tag_code)
                            
                            if tag_name in sensitive_tags:
                                result['cleaned_fields'].append(tag_name)
                                logger.debug(f"清理{ifd_name}标签: {tag_name}")
                                del ifd_dict[tag_code]
                    else:
                        logger.debug(f"{ifd_name} IFD为空或不是字典")
                else:
                    logger.debug(f"{ifd_name} IFD不存在于EXIF数据中")
            
            if 'GPS' in exif_data:
                gps_dict = exif_data['GPS']
                if gps_dict and isinstance(gps_dict, dict):
                    gps_tags_found = []
                    
                    for tag_code in list(gps_dict.keys()):
                        tag_name = self._get_tag_name('GPS', tag_code)
                        
                        if tag_name in self.GPS_TAGS:
                            gps_tags_found.append(tag_name)
                            logger.debug(f"清理GPS标签: {tag_name}")
                            del gps_dict[tag_code]
                    
                    if gps_tags_found:
                        result['removed_gps'] = True
                        result['cleaned_fields'].extend(gps_tags_found)
                        logger.info(f"已移除GPS数据: {gps_tags_found}")
                else:
                    logger.debug("GPS IFD为空或不是字典")
            else:
                logger.debug("GPS IFD不存在于EXIF数据中")
            
            if 'Interop' in exif_data:
                exif_data['Interop'] = {}
                logger.debug("已清空Interop IFD")
            if '1st' in exif_data:
                exif_data['1st'] = {}
                logger.debug("已清空1st IFD")
            
            exif_bytes = piexif.dump(exif_data)
            
            image = Image.open(input_path)
            
            if image.mode == 'RGBA':
                image = image.convert('RGB')
            
            image.save(output_path, exif=exif_bytes, quality='keep')
            image.close()
            
            if result['cleaned_fields']:
                logger.info(f"已清理 {len(result['cleaned_fields'])} 个字段")
            
        except Exception as e:
            logger.warning(f"piexif清理出错，使用PIL后备方案: {str(e)}")
            self._clean_with_pil(input_path, output_path)
            result['cleaned_fields'] = ['all_exif_fallback']
        
        return result
    
    def _clean_with_pil(self, input_path: str, output_path: str) -> None:
        """
        使用PIL清理图片元数据（完全重写图片，不保留任何EXIF）
        
        Args:
            input_path: 输入文件路径
            output_path: 输出文件路径
        """
        try:
            image = Image.open(input_path)
            
            if image.mode == 'RGBA':
                image = image.convert('RGB')
            
            data = list(image.getdata())
            image_without_exif = Image.new(image.mode, image.size)
            image_without_exif.putdata(data)
            
            image_without_exif.save(output_path, quality='keep')
            
            image.close()
            image_without_exif.close()
            
            logger.info("使用PIL后备方案清理图片元数据")
            
        except Exception as e:
            logger.error(f"PIL清理失败: {str(e)}")
            raise
