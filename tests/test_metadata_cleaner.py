#!/usr/bin/env python3
"""
元数据清理工具测试脚本
1. 创建带元数据的测试文件
2. 验证原始文件包含元数据
3. 执行元数据清理
4. 验证清理效果
"""

import os
import sys
import tempfile
import shutil
from typing import Dict, Any, List

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tests.test_file_creator import TestFileCreator
from tests.metadata_validator import MetadataValidator
from metadata_cleaner import MetadataCleaner


class TestRunner:
    """测试运行器"""
    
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
        print("元数据清理工具测试")
        print("=" * 70)
        
        print(f"\n测试目录: {self.test_dir}")
        
        result = {
            'total_tests': 0,
            'passed': 0,
            'failed': 0,
            'tests': []
        }
        
        print("\n[步骤1] 创建测试文件...")
        test_files = self.creator.create_all_test_files()
        
        print("\n[步骤2] 复制测试文件到清理目录...")
        for file_type, file_path in test_files.items():
            if os.path.exists(file_path):
                filename = os.path.basename(file_path)
                dest_path = os.path.join(self.cleaned_dir, filename)
                shutil.copy2(file_path, dest_path)
                print(f"  复制: {filename}")
        
        print("\n[步骤3] 验证原始文件包含元数据...")
        for file_type, file_path in test_files.items():
            test_name = f"验证原始{file_type.upper()}文件包含元数据"
            print(f"\n  测试: {test_name}")
            
            validation = self.validator.validate_file(file_path)
            
            test_result = {
                'test_name': test_name,
                'file_type': file_type,
                'file_path': file_path,
                'validation': validation
            }
            
            if validation.get('is_clean', True):
                print(f"  [警告] 原始文件似乎没有敏感元数据，这可能不是预期结果")
                test_result['passed'] = False
                test_result['message'] = "原始文件应该包含元数据"
            else:
                print(f"  [通过] 原始文件包含元数据: {validation.get('sensitive_fields_found', [])}")
                test_result['passed'] = True
                test_result['message'] = "原始文件正确包含元数据"
            
            result['total_tests'] += 1
            if test_result['passed']:
                result['passed'] += 1
            else:
                result['failed'] += 1
            
            result['tests'].append(test_result)
        
        print("\n[步骤4] 执行元数据清理...")
        clean_result = self.cleaner.clean_directory(self.cleaned_dir)
        print(f"  清理统计: 总计={clean_result['total']}, 成功={clean_result['success']}, 失败={clean_result['failed']}")
        
        print("\n[步骤5] 验证清理效果...")
        for file_type, original_path in test_files.items():
            filename = os.path.basename(original_path)
            cleaned_path = os.path.join(self.cleaned_dir, filename)
            
            if not os.path.exists(cleaned_path):
                print(f"  [跳过] 清理后的文件不存在: {filename}")
                continue
            
            test_name = f"验证{file_type.upper()}文件清理效果"
            print(f"\n  测试: {test_name}")
            
            validation = self.validator.validate_file(cleaned_path)
            
            test_result = {
                'test_name': test_name,
                'file_type': file_type,
                'file_path': cleaned_path,
                'validation': validation
            }
            
            if validation.get('is_clean', False):
                print(f"  [通过] 文件已成功清理，无敏感元数据")
                test_result['passed'] = True
                test_result['message'] = "清理成功"
            else:
                sensitive_fields = validation.get('sensitive_fields_found', [])
                gps_found = validation.get('gps_found', False)
                
                print(f"  [失败] 文件仍包含敏感元数据:")
                if sensitive_fields:
                    print(f"    - 敏感字段: {sensitive_fields}")
                if gps_found:
                    print(f"    - GPS数据: 存在")
                
                test_result['passed'] = False
                test_result['message'] = "清理不彻底"
                test_result['details'] = {
                    'sensitive_fields': sensitive_fields,
                    'gps_found': gps_found
                }
            
            result['total_tests'] += 1
            if test_result['passed']:
                result['passed'] += 1
            else:
                result['failed'] += 1
            
            result['tests'].append(test_result)
        
        print("\n" + "=" * 70)
        print("测试结果汇总")
        print("=" * 70)
        print(f"总测试数: {result['total_tests']}")
        print(f"通过: {result['passed']}")
        print(f"失败: {result['failed']}")
        print(f"通过率: {(result['passed'] / result['total_tests'] * 100) if result['total_tests'] > 0 else 0:.1f}%")
        
        if result['failed'] > 0:
            print("\n失败的测试:")
            for test in result['tests']:
                if not test.get('passed', True):
                    print(f"  - {test['test_name']}: {test.get('message', '未知错误')}")
        
        self._print_detailed_report(result)
        
        return result
    
    def _print_detailed_report(self, result: Dict[str, Any]) -> None:
        """
        打印详细报告
        
        Args:
            result: 测试结果
        """
        print("\n" + "=" * 70)
        print("详细报告")
        print("=" * 70)
        
        for test in result['tests']:
            status = "通过" if test.get('passed') else "失败"
            print(f"\n[{status}] {test['test_name']}")
            print(f"  文件: {test['file_path']}")
            
            validation = test.get('validation', {})
            if validation.get('sensitive_fields_found'):
                print(f"  敏感字段: {validation['sensitive_fields_found']}")
            if validation.get('gps_found'):
                print(f"  GPS数据: 存在")
            if validation.get('details'):
                print(f"  详情: {validation['details']}")
            if validation.get('error'):
                print(f"  错误: {validation['error']}")
    
    def cleanup(self) -> None:
        """清理临时目录"""
        if self.using_temp and os.path.exists(self.test_dir):
            shutil.rmtree(self.test_dir, ignore_errors=True)
            print(f"\n已清理临时测试目录: {self.test_dir}")


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description='元数据清理工具测试脚本')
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
    
    runner = TestRunner(test_dir=args.test_dir)
    
    try:
        result = runner.run_tests()
        
        if not args.keep and not args.test_dir:
            runner.cleanup()
        
        sys.exit(0 if result['failed'] == 0 else 1)
        
    except Exception as e:
        print(f"\n测试执行出错: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == '__main__':
    main()
