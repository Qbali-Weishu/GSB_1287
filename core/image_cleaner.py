"""
图片文件元数据清理器
支持 .jpg 和 .jpeg 文件
"""

import os
import tempfile
import shutil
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


class ImageCleaner:
    """图片文件元数据清理器"""
    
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
        'PageName',
        'XResolution',
        'YResolution',
        'ResolutionUnit',
        'Orientation',
        'ExifVersion',
        'FlashpixVersion',
        'ColorSpace',
        'ComponentsConfiguration',
        'CompressedBitsPerPixel',
        'PixelXDimension',
        'PixelYDimension',
        'MakerNote',
        'UserComment',
        'RelatedSoundFile',
        'DateTimeOriginal',
        'DateTimeDigitized',
        'SubSecTime',
        'SubSecTimeOriginal',
        'SubSecTimeDigitized',
        'ExposureTime',
        'FNumber',
        'ExposureProgram',
        'SpectralSensitivity',
        'ISOSpeedRatings',
        'OECF',
        'SensitivityType',
        'StandardOutputSensitivity',
        'RecommendedExposureIndex',
        'ISOSpeed',
        'ISOSpeedLatitudeyyy',
        'ISOSpeedLatitudezzz',
        'ExposureBiasValue',
        'MaxApertureValue',
        'SubjectDistance',
        'MeteringMode',
        'LightSource',
        'Flash',
        'FocalLength',
        'SubjectArea',
        'FlashEnergy',
        'SpatialFrequencyResponse',
        'Noise',
        'FocalPlaneXResolution',
        'FocalPlaneYResolution',
        'FocalPlaneResolutionUnit',
        'SubjectLocation',
        'ExposureIndex',
        'SensingMethod',
        'FileSource',
        'SceneType',
        'CFAPattern',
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
        'DeviceSettingDescription',
        'SubjectDistanceRange',
        'ImageUniqueID',
        'CameraOwnerName',
        'BodySerialNumber',
        'LensSpecification',
        'LensMake',
        'LensModel',
        'LensSerialNumber',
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
    
    def clean(self, file_path: str) -> bool:
        """
        清理图片文件的元数据
        
        Args:
            file_path: 文件路径
            
        Returns:
            是否清理成功
        """
        if not os.path.isfile(file_path):
            return False
        
        try:
            temp_dir = tempfile.mkdtemp()
            temp_output = os.path.join(temp_dir, 'cleaned.jpg')
            
            try:
                if HAS_PIEXIF:
                    self._clean_with_piexif(file_path, temp_output)
                else:
                    self._clean_with_pil(file_path, temp_output)
                
                if os.path.exists(temp_output):
                    backup_path = f"{file_path}.tmp"
                    shutil.move(file_path, backup_path)
                    
                    try:
                        shutil.move(temp_output, file_path)
                        if os.path.exists(backup_path):
                            os.remove(backup_path)
                    except Exception as e:
                        if os.path.exists(backup_path):
                            shutil.move(backup_path, file_path)
                        raise e
                
                return True
                
            finally:
                shutil.rmtree(temp_dir, ignore_errors=True)
                
        except Exception as e:
            print(f"清理图片文件时出错: {file_path}, 错误: {str(e)}")
            return False
    
    def _clean_with_piexif(self, input_path: str, output_path: str) -> None:
        """
        使用piexif清理EXIF数据
        
        Args:
            input_path: 输入文件路径
            output_path: 输出文件路径
        """
        try:
            exif_data = piexif.load(input_path)
            
            cleaned_exif = {'0th': {}, 'Exif': {}, 'GPS': {}, 'Interop': {}, '1st': {}}
            
            for ifd_name in cleaned_exif.keys():
                if ifd_name in exif_data:
                    cleaned_exif[ifd_name] = {}
            
            exif_bytes = piexif.dump(cleaned_exif)
            
            image = Image.open(input_path)
            
            if image.mode == 'RGBA':
                image = image.convert('RGB')
            
            image.save(output_path, exif=exif_bytes, quality='keep')
            image.close()
            
        except Exception as e:
            self._clean_with_pil(input_path, output_path)
    
    def _clean_with_pil(self, input_path: str, output_path: str) -> None:
        """
        使用PIL清理图片元数据
        
        Args:
            input_path: 输入文件路径
            output_path: 输出文件路径
        """
        image = Image.open(input_path)
        
        if image.mode == 'RGBA':
            image = image.convert('RGB')
        
        data = list(image.getdata())
        image_without_exif = Image.new(image.mode, image.size)
        image_without_exif.putdata(data)
        
        image_without_exif.save(output_path, quality='keep')
        
        image.close()
        image_without_exif.close()
