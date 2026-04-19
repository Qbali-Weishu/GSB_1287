#!/usr/bin/env python3
"""
元数据清理工具测试脚本 - 重新设计版本

测试流程：
1. 创建带元数据的测试文件
2. 验证原始文件包含预期的敏感元数据（字段级别，包括XMP）
3. 执行元数据清理
4. 验证清理后文件不包含敏感元数据（字段级别）
"""

import os
import sys
import tempfile
import shutil
import logging
from typing import Dict, Any, List, Tuple

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tests.test_file_creator import TestFileCreator
from tests.metadata_validator import MetadataValidator
from metadata_cleaner import MetadataCleaner


logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class FieldLevelTest:
    """字段级别测试定义"""
    
    TEST_CASES = {
        'office': {
            'expected_fields': [
                'creator',
                'lastModifiedBy',
                'title',
                'subject',
                'description',
                'keywords',
                'revision',
                'created',
                'modified'
            ],
            'app_fields': [
                'company',
                'manager'
            ]
        },
        'pdf': {
            'expected_fields': [
                '/Title',
                '/Author',
                '/Subject',
                '/Keywords'
            ],
            'xmp_expected': True,
            'xmp_fields': [
                'xmp_metadata_present',
                'dc:title',
                'dc:creator',
                'dc:description',
                'dc:subject',
                'pdf:Keywords',
                'xmp:CreatorTool'
            ]
        },
        'image': {
            'expected_fields': [
                'Artist',
                'DateTime',
                'DateTimeOriginal',
                'DateTimeDigitized',
                'Make',
                'Model',
                'Software',
                'ImageDescription'
            ],
            'gps_fields': [
                'GPSLatitudeRef',
                'GPSLatitude',
                'GPSLongitudeRef',
                'GPSLongitude',
                'GPSAltitudeRef',
                'GPSAltitude',
                'GPSTimeStamp',
                'GPSDateStamp'
            ]
        }
    }


class TestRunner:
    """测试运行器 - 重新设计版本"""
    
    def __init__(self, test_dir: str = None):
        """
        初始化测试运行器
        
        Args:
            test_dir: 测试目录（可选，使用临时目录）
        """
        if test_dir:
            self.test_dir = test_dir
            self.using_temp = False
        else:
            self.test_dir = tempfile.mkdtemp()
            self.using_temp = True
        
        self.original_dir = os.path.join(self.test_dir, 'original')
        self.cleaned_dir = os.path.join(self.test_dir, 'cleaned')
        
        os.makedirs(self.original_dir, exist_ok=True)
        os.makedirs(self.cleaned_dir, exist_ok=True)
        
        self.creator = TestFileCreator(self.original_dir)
        self.validator = MetadataValidator()
        self.cleaner = MetadataCleaner(recursive=True, backup=False)
        
        self.test_results = []
    
    def run_tests(self) -> Dict[str, Any]:
        """
        运行所有测试
        
        Returns:
            测试结果
        """
        print("=" * 70)
        print("元数据清理工具测试 - 字段级别验证（含XMP）")
        print("=" * 70)
        
        print(f"\n测试目录: {self.test_dir}")
        
        result = {
            'total_tests': 0,
            'passed': 0,
            'failed': 0,
            'tests': [],
            'summary': {}
        }
        
        print("\n[步骤1] 创建测试文件...")
        test_files = self.creator.create_all_test_files()
        
        print("\n[步骤2] 复制测试文件到清理目录...")
        file_mapping = {}
        for file_type, file_path in test_files.items():
            if os.path.exists(file_path):
                filename = os.path.basename(file_path)
                dest_path = os.path.join(self.cleaned_dir, filename)
                shutil.copy2(file_path, dest_path)
                file_mapping[file_type] = {
                    'original': file_path,
                    'cleaned': dest_path,
                    'filename': filename
                }
                print(f"  复制: {filename}")
        
        print("\n" + "=" * 70)
        print("测试阶段1: 验证原始文件包含预期元数据")
        print("=" * 70)
        
        for file_type, paths in file_mapping.items():
            test_result = self._test_original_file(file_type, paths['original'])
            result['tests'].append(test_result)
            result['total_tests'] += 1
            
            if test_result['passed']:
                result['passed'] += 1
            else:
                result['failed'] += 1
        
        print("\n" + "=" * 70)
        print("测试阶段2: 执行元数据清理")
        print("=" * 70)
        
        clean_result = self.cleaner.clean_directory(self.cleaned_dir)
        print(f"  清理统计: 总计={clean_result['total']}, 成功={clean_result['success']}, 失败={clean_result['failed']}")
        
        print("\n" + "=" * 70)
        print("测试阶段3: 验证清理效果")
        print("=" * 70)
        
        for file_type, paths in file_mapping.items():
            test_result = self._test_cleaned_file(file_type, paths['cleaned'])
            result['tests'].append(test_result)
            result['total_tests'] += 1
            
            if test_result['passed']:
                result['passed'] += 1
            else:
                result['failed'] += 1
        
        self._print_final_report(result)
        
        return result
    
    def _test_original_file(self, file_type: str, file_path: str) -> Dict[str, Any]:
        """
        测试原始文件 - 验证包含预期元数据（包括XMP）
        
        Args:
            file_type: 文件类型
            file_path: 文件路径
            
        Returns:
            测试结果
        """
        test_name = f"原始{file_type.upper()}文件元数据验证"
        print(f"\n  测试: {test_name}")
        print(f"    文件: {file_path}")
        
        result = {
            'test_name': test_name,
            'test_phase': 'original_validation',
            'file_type': file_type,
            'file_path': file_path,
            'passed': False,
            'expected_fields': [],
            'found_fields': [],
            'missing_fields': [],
            'xmp_expected': False,
            'xmp_found': False,
            'error': None
        }
        
        try:
            validation = self.validator.validate_file(file_path)
            result['validation'] = validation
            
            if validation.get('error'):
                result['error'] = validation['error']
                print(f"    [错误] {validation['error']}")
                logger.error(f"验证原始文件出错: {validation['error']}")
                return result
            
            expected_fields = self._get_expected_fields(file_type)
            result['expected_fields'] = expected_fields
            
            found_fields = validation.get('sensitive_fields_found', [])
            result['found_fields'] = found_fields
            
            missing_fields = [f for f in expected_fields if f not in found_fields]
            result['missing_fields'] = missing_fields
            
            print(f"    预期字段: {expected_fields}")
            print(f"    实际发现: {found_fields}")
            
            xmp_expected = False
            xmp_found = validation.get('xmp_found', False)
            
            if file_type == 'pdf':
                xmp_expected = FieldLevelTest.TEST_CASES['pdf'].get('xmp_expected', False)
                result['xmp_expected'] = xmp_expected
                result['xmp_found'] = xmp_found
                
                if xmp_expected:
                    print(f"\n    [XMP验证]")
                    print(f"      预期XMP: 是")
                    print(f"      实际XMP: {'存在' if xmp_found else '不存在'}")
                    
                    if not xmp_found:
                        logger.warning(f"PDF原始文件缺少预期的XMP元数据")
                        print(f"      [警告] 预期的XMP元数据不存在")
                    else:
                        logger.info(f"PDF原始文件包含XMP元数据")
                        print(f"      [信息] XMP元数据存在")
            
            all_passed = True
            
            if missing_fields:
                print(f"    [失败] 缺少字段: {missing_fields}")
                logger.warning(f"原始{file_type}文件缺少字段: {missing_fields}")
                all_passed = False
                result['message'] = f"缺少字段: {missing_fields}"
            
            if file_type == 'pdf' and xmp_expected and not xmp_found:
                if all_passed:
                    result['message'] = "缺少预期的XMP元数据"
                else:
                    result['message'] += "，且缺少预期的XMP元数据"
                all_passed = False
            
            if all_passed:
                print(f"    [通过] 所有预期字段和元数据都存在")
                result['passed'] = True
                if file_type == 'pdf' and xmp_found:
                    result['message'] = "所有预期字段存在，XMP元数据存在"
                else:
                    result['message'] = "所有预期字段都存在"
            
            if file_type == 'image':
                gps_expected = FieldLevelTest.TEST_CASES['image'].get('gps_fields', [])
                gps_found = validation.get('gps_found', False)
                
                if gps_expected:
                    print(f"\n    [GPS验证]")
                    print(f"      预期GPS字段: {len(gps_expected)} 个")
                    print(f"      实际GPS数据: {'存在' if gps_found else '不存在'}")
                    
                    if not gps_found:
                        logger.warning(f"图片原始文件缺少预期的GPS数据")
                        print(f"      [警告] 预期的GPS数据不存在")
                    else:
                        logger.info(f"图片原始文件包含GPS数据")
                        print(f"      [信息] GPS数据存在")
                
                result['gps_expected'] = gps_expected
                result['gps_found'] = gps_found
                
        except Exception as e:
            result['error'] = str(e)
            logger.exception(f"测试原始文件时发生异常: {str(e)}")
            print(f"    [异常] {str(e)}")
        
        return result
    
    def _test_cleaned_file(self, file_type: str, file_path: str) -> Dict[str, Any]:
        """
        测试清理后文件 - 验证不包含敏感元数据（包括XMP）
        
        Args:
            file_type: 文件类型
            file_path: 文件路径
            
        Returns:
            测试结果
        """
        test_name = f"{file_type.upper()}文件清理效果验证"
        print(f"\n  测试: {test_name}")
        print(f"    文件: {file_path}")
        
        result = {
            'test_name': test_name,
            'test_phase': 'cleaned_validation',
            'file_type': file_type,
            'file_path': file_path,
            'passed': False,
            'remaining_fields': [],
            'gps_remaining': False,
            'xmp_remaining': False,
            'error': None
        }
        
        try:
            validation = self.validator.validate_file(file_path)
            result['validation'] = validation
            
            if validation.get('error'):
                result['error'] = validation['error']
                print(f"    [错误] {validation['error']}")
                logger.error(f"验证清理后文件出错: {validation['error']}")
                return result
            
            is_clean = validation.get('is_clean', False)
            remaining_fields = validation.get('sensitive_fields_found', [])
            gps_remaining = validation.get('gps_found', False)
            xmp_remaining = validation.get('xmp_found', False)
            
            result['remaining_fields'] = remaining_fields
            result['gps_remaining'] = gps_remaining
            result['xmp_remaining'] = xmp_remaining
            
            all_clean = True
            
            if remaining_fields:
                print(f"    [失败] 仍有残留字段: {remaining_fields}")
                logger.warning(f"{file_type}文件清理后仍有残留字段: {remaining_fields}")
                all_clean = False
                result['message'] = f"残留字段: {remaining_fields}"
            
            if gps_remaining:
                print(f"    [失败] GPS数据仍存在")
                logger.warning(f"{file_type}文件清理后GPS数据仍存在")
                if all_clean:
                    result['message'] = "GPS数据仍存在"
                else:
                    result['message'] += "，GPS数据仍存在"
                all_clean = False
            
            if xmp_remaining:
                print(f"    [失败] XMP元数据仍存在")
                logger.warning(f"{file_type}文件清理后XMP元数据仍存在")
                if all_clean:
                    result['message'] = "XMP元数据仍存在"
                else:
                    result['message'] += "，XMP元数据仍存在"
                all_clean = False
            
            if xmp_remaining:
                print(f"\n    [XMP残留详情]")
                print(f"      XMP状态: 仍存在")
                if validation.get('details'):
                    for key, value in validation['details'].items():
                        if 'xmp' in key.lower() or 'XMP' in key:
                            print(f"      {key}: {value}")
            
            if all_clean:
                if is_clean:
                    print(f"    [通过] 所有敏感元数据已清理")
                    result['passed'] = True
                    result['message'] = "清理成功，所有敏感元数据已移除"
                else:
                    print(f"    [警告] is_clean标志为False，但未发现具体字段")
                    logger.warning(f"{file_type}文件is_clean标志为False，但未发现具体字段")
                    result['passed'] = False
                    result['message'] = "is_clean标志为False，但未发现具体字段"
            
            if validation.get('details'):
                details_str = str(validation['details'])[:200]
                print(f"    详情: {details_str}")
                
        except Exception as e:
            result['error'] = str(e)
            logger.exception(f"测试清理后文件时发生异常: {str(e)}")
            print(f"    [异常] {str(e)}")
        
        return result
    
    def _get_expected_fields(self, file_type: str) -> List[str]:
        """
        获取预期的字段列表
        
        Args:
            file_type: 文件类型
            
        Returns:
            字段列表
        """
        if file_type in FieldLevelTest.TEST_CASES:
            fields = FieldLevelTest.TEST_CASES[file_type].get('expected_fields', [])
            
            if file_type == 'office':
                app_fields = FieldLevelTest.TEST_CASES[file_type].get('app_fields', [])
                fields = fields + app_fields
            
            return list(set(fields))
        return []
    
    def _print_final_report(self, result: Dict[str, Any]) -> None:
        """
        打印最终报告
        
        Args:
            result: 测试结果
        """
        print("\n" + "=" * 70)
        print("测试结果汇总")
        print("=" * 70)
        print(f"  总测试数: {result['total_tests']}")
        print(f"  通过: {result['passed']}")
        print(f"  失败: {result['failed']}")
        pass_rate = (result['passed'] / result['total_tests'] * 100) if result['total_tests'] > 0 else 0
        print(f"  通过率: {pass_rate:.1f}%")
        
        if result['failed'] > 0:
            print("\n[失败的测试]")
            for test in result['tests']:
                if not test.get('passed', True):
                    print(f"\n  - {test['test_name']}")
                    print(f"    文件: {test['file_path']}")
                    
                    if test.get('missing_fields'):
                        print(f"    缺少字段: {test['missing_fields']}")
                    if test.get('remaining_fields'):
                        print(f"    残留字段: {test['remaining_fields']}")
                    if test.get('gps_remaining'):
                        print(f"    GPS数据: 仍存在")
                    if test.get('xmp_remaining'):
                        print(f"    XMP元数据: 仍存在")
                    if test.get('error'):
                        print(f"    错误: {test['error']}")
                    if test.get('message'):
                        print(f"    消息: {test['message']}")
        
        print("\n[详细测试结果]")
        for test in result['tests']:
            status = "✓ 通过" if test.get('passed') else "✗ 失败"
            phase = "原始验证" if test.get('test_phase') == 'original_validation' else "清理验证"
            print(f"\n  [{status}] {test['test_name']} ({phase})")
            print(f"    文件: {test['file_path']}")
            
            if test.get('expected_fields'):
                print(f"    预期字段: {test['expected_fields']}")
            if test.get('found_fields'):
                print(f"    发现字段: {test['found_fields']}")
            if test.get('missing_fields'):
                print(f"    缺少字段: {test['missing_fields']}")
            if test.get('remaining_fields'):
                print(f"    残留字段: {test['remaining_fields']}")
            
            if test.get('xmp_expected'):
                print(f"    XMP预期: 是")
            if test.get('xmp_found'):
                print(f"    XMP发现: 存在")
            if test.get('xmp_remaining'):
                print(f"    XMP残留: 是")
            
            if 'gps_expected' in test:
                gps_expected = test.get('gps_expected', [])
                print(f"    GPS预期: {'是 (' + str(len(gps_expected)) + ' 个字段)' if gps_expected else '否'}")
            if 'gps_found' in test:
                print(f"    GPS发现: {'存在' if test.get('gps_found') else '不存在'}")
            if test.get('gps_remaining'):
                print(f"    GPS残留: 是")
            
            if test.get('message'):
                print(f"    结果: {test['message']}")
    
    def cleanup(self) -> None:
        """清理临时目录"""
        if self.using_temp and os.path.exists(self.test_dir):
            try:
                shutil.rmtree(self.test_dir, ignore_errors=True)
                print(f"\n已清理临时测试目录: {self.test_dir}")
                logger.info(f"已清理临时测试目录: {self.test_dir}")
            except Exception as e:
                logger.warning(f"清理临时目录时出错: {str(e)}")


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description='元数据清理工具测试脚本 - 字段级别验证（含XMP）')
    parser.add_argument(
        '-d', '--test-dir', 
        help='测试目录路径（不指定则使用临时目录）'
    )
    parser.add_argument(
        '-k', '--keep', 
        action='store_true',
        help='保留测试目录（不删除）'
    )
    parser.add_argument(
        '-v', '--verbose', 
        action='store_true',
        help='显示详细输出'
    )
    
    args = parser.parse_args()
    
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
        logger.debug("已启用详细输出模式")
    
    runner = TestRunner(test_dir=args.test_dir)
    
    try:
        result = runner.run_tests()
        
        if not args.keep and not args.test_dir:
            runner.cleanup()
        
        sys.exit(0 if result['failed'] == 0 else 1)
        
    except Exception as e:
        print(f"\n测试执行出错: {str(e)}")
        logger.exception("测试执行出错")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == '__main__':
    main()
