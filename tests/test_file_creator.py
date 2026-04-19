"""
测试文件创建器 - 创建带元数据的测试文件
"""

import os
import tempfile
import zipfile
import shutil
import xml.etree.ElementTree as ET
from datetime import datetime
from typing import Dict, Any, List

try:
    from docx import Document
    HAS_DOCX = True
except ImportError:
    HAS_DOCX = False

try:
    from openpyxl import Workbook
    HAS_OPENPYXL = True
except ImportError:
    HAS_OPENPYXL = False

try:
    from reportlab.pdfgen import canvas
    from reportlab.lib.pagesizes import letter
    HAS_REPORTLAB = True
except ImportError:
    HAS_REPORTLAB = False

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


class TestFileCreator:
    """测试文件创建器"""
    
    TEST_METADATA = {
        'author': 'Test Author',
        'company': 'Test Company',
        'title': 'Test Document Title',
        'subject': 'Test Subject',
        'keywords': 'test, metadata, privacy',
        'comments': 'This is a test comment',
        'manager': 'Test Manager',
        'created': '2024-01-15T10:30:00Z',
        'modified': '2024-01-20T14:45:00Z',
        'last_modified_by': 'Last Editor',
        'revision': '5'
    }
    
    GPS_METADATA = {
        'GPSLatitudeRef': 'N',
        'GPSLatitude': (37, 48, 33.12),
        'GPSLongitudeRef': 'W',
        'GPSLongitude': (122, 27, 12.34),
        'GPSAltitudeRef': 0,
        'GPSAltitude': (100, 1),
        'GPSTimeStamp': ((12, 1), (30, 1), (45, 1)),
        'GPSDateStamp': '2024:01:15'
    }
    
    def __init__(self, output_dir: str):
        """
        初始化测试文件创建器
        
        Args:
            output_dir: 输出目录
        """
        self.output_dir = output_dir
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)
    
    def create_test_docx(self, filename: str = 'test_document.docx') -> str:
        """
        创建带元数据的测试Word文档
        
        Args:
            filename: 文件名
            
        Returns:
            完整文件路径
        """
        file_path = os.path.join(self.output_dir, filename)
        
        if HAS_DOCX:
            doc = Document()
            doc.add_heading('Test Document', 0)
            doc.add_paragraph('This is a test document with metadata.')
            doc.add_paragraph('It contains sensitive information that should be removed.')
            
            core_properties = doc.core_properties
            core_properties.author = self.TEST_METADATA['author']
            core_properties.title = self.TEST_METADATA['title']
            core_properties.subject = self.TEST_METADATA['subject']
            core_properties.keywords = self.TEST_METADATA['keywords']
            core_properties.comments = self.TEST_METADATA['comments']
            core_properties.last_modified_by = self.TEST_METADATA['last_modified_by']
            core_properties.revision = int(self.TEST_METADATA['revision'])
            
            doc.save(file_path)
            print(f"创建测试DOCX文件: {file_path}")
        else:
            self._create_simple_docx(file_path)
        
        return file_path
    
    def _create_simple_docx(self, file_path: str) -> None:
        """
        创建简单的DOCX文件（不使用python-docx库）
        
        Args:
            file_path: 文件路径
        """
        temp_dir = tempfile.mkdtemp()
        
        try:
            doc_props_dir = os.path.join(temp_dir, 'docProps')
            os.makedirs(doc_props_dir)
            
            core_xml = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" xmlns:dcmitype="http://purl.org/dc/dcmitype/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <dc:title>''' + self.TEST_METADATA['title'] + '''</dc:title>
  <dc:subject>''' + self.TEST_METADATA['subject'] + '''</dc:subject>
  <dc:creator>''' + self.TEST_METADATA['author'] + '''</dc:creator>
  <cp:keywords>''' + self.TEST_METADATA['keywords'] + '''</cp:keywords>
  <dc:description>''' + self.TEST_METADATA['comments'] + '''</dc:description>
  <cp:lastModifiedBy>''' + self.TEST_METADATA['last_modified_by'] + '''</cp:lastModifiedBy>
  <cp:revision>''' + self.TEST_METADATA['revision'] + '''</cp:revision>
  <dcterms:created xsi:type="dcterms:W3CDTF">''' + self.TEST_METADATA['created'] + '''</dcterms:created>
  <dcterms:modified xsi:type="dcterms:W3CDTF">''' + self.TEST_METADATA['modified'] + '''</dcterms:modified>
</cp:coreProperties>'''
            
            with open(os.path.join(doc_props_dir, 'core.xml'), 'w', encoding='utf-8') as f:
                f.write(core_xml)
            
            app_xml = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties" xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">
  <Application>Microsoft Office Word</Application>
  <Company>''' + self.TEST_METADATA['company'] + '''</Company>
  <Manager>''' + self.TEST_METADATA['manager'] + '''</Manager>
  <Template>Normal.dotm</Template>
  <Pages>1</Pages>
  <Words>10</Words>
  <Characters>50</Characters>
  <CharactersWithSpaces>60</CharactersWithSpaces>
  <Lines>2</Lines>
  <Paragraphs>1</Paragraphs>
</Properties>'''
            
            with open(os.path.join(doc_props_dir, 'app.xml'), 'w', encoding='utf-8') as f:
                f.write(app_xml)
            
            word_dir = os.path.join(temp_dir, 'word')
            os.makedirs(word_dir)
            
            document_xml = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:body>
    <w:p>
      <w:r>
        <w:t>Test Document</w:t>
      </w:r>
    </w:p>
    <w:p>
      <w:r>
        <w:t>This is a test document with metadata.</w:t>
      </w:r>
    </w:p>
  </w:body>
</w:document>'''
            
            with open(os.path.join(word_dir, 'document.xml'), 'w', encoding='utf-8') as f:
                f.write(document_xml)
            
            rels_dir = os.path.join(temp_dir, '_rels')
            os.makedirs(rels_dir)
            
            rels_xml = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>'''
            
            with open(os.path.join(rels_dir, '.rels'), 'w', encoding='utf-8') as f:
                f.write(rels_xml)
            
            content_types_xml = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
  <Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>
  <Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>
</Types>'''
            
            with open(os.path.join(temp_dir, '[Content_Types].xml'), 'w', encoding='utf-8') as f:
                f.write(content_types_xml)
            
            with zipfile.ZipFile(file_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
                for root, dirs, files in os.walk(temp_dir):
                    for file in files:
                        file_path_zip = os.path.join(root, file)
                        arcname = os.path.relpath(file_path_zip, temp_dir)
                        zipf.write(file_path_zip, arcname)
            
            print(f"创建简单DOCX文件: {file_path}")
            
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)
    
    def create_test_xlsx(self, filename: str = 'test_spreadsheet.xlsx') -> str:
        """
        创建带元数据的测试Excel文件
        
        Args:
            filename: 文件名
            
        Returns:
            完整文件路径
        """
        file_path = os.path.join(self.output_dir, filename)
        
        if HAS_OPENPYXL:
            wb = Workbook()
            ws = wb.active
            ws.title = 'Test Sheet'
            
            ws['A1'] = 'Test Data'
            ws['A2'] = 'This is a test spreadsheet'
            ws['A3'] = 'with metadata'
            
            wb.properties.creator = self.TEST_METADATA['author']
            wb.properties.title = self.TEST_METADATA['title']
            wb.properties.subject = self.TEST_METADATA['subject']
            wb.properties.keywords = self.TEST_METADATA['keywords']
            wb.properties.description = self.TEST_METADATA['comments']
            wb.properties.lastModifiedBy = self.TEST_METADATA['last_modified_by']
            wb.properties.revision = int(self.TEST_METADATA['revision'])
            
            wb.save(file_path)
            print(f"创建测试XLSX文件: {file_path}")
        else:
            self._create_simple_xlsx(file_path)
        
        return file_path
    
    def _create_simple_xlsx(self, file_path: str) -> None:
        """
        创建简单的XLSX文件
        
        Args:
            file_path: 文件路径
        """
        temp_dir = tempfile.mkdtemp()
        
        try:
            doc_props_dir = os.path.join(temp_dir, 'docProps')
            os.makedirs(doc_props_dir)
            
            core_xml = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" xmlns:dcmitype="http://purl.org/dc/dcmitype/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <dc:title>''' + self.TEST_METADATA['title'] + '''</dc:title>
  <dc:subject>''' + self.TEST_METADATA['subject'] + '''</dc:subject>
  <dc:creator>''' + self.TEST_METADATA['author'] + '''</dc:creator>
  <cp:keywords>''' + self.TEST_METADATA['keywords'] + '''</cp:keywords>
  <dc:description>''' + self.TEST_METADATA['comments'] + '''</dc:description>
  <cp:lastModifiedBy>''' + self.TEST_METADATA['last_modified_by'] + '''</cp:lastModifiedBy>
  <cp:revision>''' + self.TEST_METADATA['revision'] + '''</cp:revision>
  <dcterms:created xsi:type="dcterms:W3CDTF">''' + self.TEST_METADATA['created'] + '''</dcterms:created>
  <dcterms:modified xsi:type="dcterms:W3CDTF">''' + self.TEST_METADATA['modified'] + '''</dcterms:modified>
</cp:coreProperties>'''
            
            with open(os.path.join(doc_props_dir, 'core.xml'), 'w', encoding='utf-8') as f:
                f.write(core_xml)
            
            app_xml = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties" xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">
  <Application>Microsoft Excel</Application>
  <Company>''' + self.TEST_METADATA['company'] + '''</Company>
  <Manager>''' + self.TEST_METADATA['manager'] + '''</Manager>
</Properties>'''
            
            with open(os.path.join(doc_props_dir, 'app.xml'), 'w', encoding='utf-8') as f:
                f.write(app_xml)
            
            xl_dir = os.path.join(temp_dir, 'xl')
            os.makedirs(xl_dir)
            
            workbook_xml = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
  <sheets>
    <sheet name="Sheet1" sheetId="1" r:id="rId1"/>
  </sheets>
</workbook>'''
            
            with open(os.path.join(xl_dir, 'workbook.xml'), 'w', encoding='utf-8') as f:
                f.write(workbook_xml)
            
            worksheets_dir = os.path.join(xl_dir, 'worksheets')
            os.makedirs(worksheets_dir)
            
            sheet1_xml = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
  <sheetData>
    <row r="1">
      <c r="A1" t="str">
        <v>Test Data</v>
      </c>
    </row>
  </sheetData>
</worksheet>'''
            
            with open(os.path.join(worksheets_dir, 'sheet1.xml'), 'w', encoding='utf-8') as f:
                f.write(sheet1_xml)
            
            rels_dir = os.path.join(temp_dir, '_rels')
            os.makedirs(rels_dir)
            
            rels_xml = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>
</Relationships>'''
            
            with open(os.path.join(rels_dir, '.rels'), 'w', encoding='utf-8') as f:
                f.write(rels_xml)
            
            xl_rels_dir = os.path.join(xl_dir, '_rels')
            os.makedirs(xl_rels_dir)
            
            workbook_rels_xml = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>
</Relationships>'''
            
            with open(os.path.join(xl_rels_dir, 'workbook.xml.rels'), 'w', encoding='utf-8') as f:
                f.write(workbook_rels_xml)
            
            content_types_xml = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
  <Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
  <Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>
  <Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>
</Types>'''
            
            with open(os.path.join(temp_dir, '[Content_Types].xml'), 'w', encoding='utf-8') as f:
                f.write(content_types_xml)
            
            with zipfile.ZipFile(file_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
                for root, dirs, files in os.walk(temp_dir):
                    for file in files:
                        file_path_zip = os.path.join(root, file)
                        arcname = os.path.relpath(file_path_zip, temp_dir)
                        zipf.write(file_path_zip, arcname)
            
            print(f"创建简单XLSX文件: {file_path}")
            
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)
    
    def create_test_pdf(self, filename: str = 'test_document.pdf') -> str:
        """
        创建带元数据的测试PDF文件
        
        Args:
            filename: 文件名
            
        Returns:
            完整文件路径
        """
        file_path = os.path.join(self.output_dir, filename)
        
        if HAS_REPORTLAB:
            c = canvas.Canvas(file_path, pagesize=letter)
            
            c.setTitle(self.TEST_METADATA['title'])
            c.setAuthor(self.TEST_METADATA['author'])
            c.setSubject(self.TEST_METADATA['subject'])
            c.setKeywords(self.TEST_METADATA['keywords'])
            
            c.drawString(100, 700, 'Test PDF Document')
            c.drawString(100, 680, 'This is a test PDF with metadata.')
            c.drawString(100, 660, 'It contains sensitive information.')
            
            c.showPage()
            c.save()
            
            print(f"创建测试PDF文件: {file_path}")
        else:
            self._create_simple_pdf(file_path)
        
        return file_path
    
    def _create_simple_pdf(self, file_path: str) -> None:
        """
        创建简单的PDF文件
        
        Args:
            file_path: 文件路径
        """
        pdf_content = '''%PDF-1.4
1 0 obj
<< /Title (''' + self.TEST_METADATA['title'] + ''')
   /Author (''' + self.TEST_METADATA['author'] + ''')
   /Subject (''' + self.TEST_METADATA['subject'] + ''')
   /Keywords (''' + self.TEST_METADATA['keywords'] + ''')
   /Creator (Test Creator)
   /Producer (Test Producer)
>>
endobj
2 0 obj
<< /Type /Catalog
   /Pages 3 0 R
>>
endobj
3 0 obj
<< /Type /Pages
   /Kids [4 0 R]
   /Count 1
>>
endobj
4 0 obj
<< /Type /Page
   /Parent 3 0 R
   /MediaBox [0 0 612 792]
>>
endobj
xref
0 5
0000000000 65535 f 
0000000009 00000 n 
0000000180 00000 n 
0000000230 00000 n 
0000000280 00000 n 
trailer
<< /Size 5
   /Root 2 0 R
   /Info 1 0 R
>>
startxref
350
%%EOF'''
        
        with open(file_path, 'w', encoding='latin-1') as f:
            f.write(pdf_content)
        
        print(f"创建简单PDF文件: {file_path}")
    
    def create_test_jpeg(self, filename: str = 'test_image.jpg') -> str:
        """
        创建带元数据的测试JPEG图片
        
        Args:
            filename: 文件名
            
        Returns:
            完整文件路径
        """
        file_path = os.path.join(self.output_dir, filename)
        
        if HAS_PIL:
            img = Image.new('RGB', (100, 100), color=(255, 200, 150))
            
            if HAS_PIEXIF:
                exif_dict = {'0th': {}, 'Exif': {}, 'GPS': {}, 'Interop': {}, '1st': {}}
                
                exif_dict['0th'][piexif.ImageIFD.Artist] = self.TEST_METADATA['author']
                exif_dict['0th'][piexif.ImageIFD.ImageDescription] = self.TEST_METADATA['comments']
                exif_dict['0th'][piexif.ImageIFD.DocumentName] = self.TEST_METADATA['title']
                exif_dict['0th'][piexif.ImageIFD.DateTime] = '2024:01:15 10:30:00'
                
                exif_dict['Exif'][piexif.ExifIFD.DateTimeOriginal] = '2024:01:15 10:30:00'
                exif_dict['Exif'][piexif.ExifIFD.DateTimeDigitized] = '2024:01:15 10:30:00'
                exif_dict['Exif'][piexif.ExifIFD.Make] = 'Test Camera Manufacturer'
                exif_dict['Exif'][piexif.ExifIFD.Model] = 'Test Camera Model'
                exif_dict['Exif'][piexif.ExifIFD.Software] = 'Test Software 1.0'
                
                exif_dict['GPS'][piexif.GPSIFD.GPSLatitudeRef] = 'N'
                exif_dict['GPS'][piexif.GPSIFD.GPSLatitude] = ((37, 1), (48, 1), (3312, 100))
                exif_dict['GPS'][piexif.GPSIFD.GPSLongitudeRef] = 'W'
                exif_dict['GPS'][piexif.GPSIFD.GPSLongitude] = ((122, 1), (27, 1), (1234, 100))
                exif_dict['GPS'][piexif.GPSIFD.GPSAltitudeRef] = 0
                exif_dict['GPS'][piexif.GPSIFD.GPSAltitude] = (100, 1)
                exif_dict['GPS'][piexif.GPSIFD.GPSDateStamp] = '2024:01:15'
                exif_dict['GPS'][piexif.GPSIFD.GPSTimeStamp] = ((12, 1), (30, 1), (45, 1))
                
                exif_bytes = piexif.dump(exif_dict)
                img.save(file_path, exif=exif_bytes)
            else:
                img.save(file_path)
            
            print(f"创建测试JPEG文件: {file_path}")
        else:
            self._create_simple_jpeg(file_path)
        
        return file_path
    
    def _create_simple_jpeg(self, file_path: str) -> None:
        """
        创建简单的JPEG文件（最小有效JPEG）
        
        Args:
            file_path: 文件路径
        """
        jpeg_bytes = bytes([
            0xFF, 0xD8,
            0xFF, 0xE0, 0x00, 0x10,
            0x4A, 0x46, 0x49, 0x46, 0x00,
            0x01, 0x01, 0x00, 0x00, 0x01, 0x00, 0x01, 0x00, 0x00,
            0xFF, 0xDB, 0x00, 0x43,
            0x00, 0x01, 0x01, 0x01, 0x01, 0x01, 0x01, 0x01,
            0x01, 0x01, 0x01, 0x01, 0x01, 0x01, 0x01, 0x01,
            0x01, 0x01, 0x01, 0x01, 0x01, 0x01, 0x01, 0x01,
            0x01, 0x01, 0x01, 0x01, 0x01, 0x01, 0x01, 0x01,
            0x01, 0x01, 0x01, 0x01, 0x01, 0x01, 0x01, 0x01,
            0x01, 0x01, 0x01, 0x01, 0x01, 0x01, 0x01, 0x01,
            0x01, 0x01, 0x01, 0x01, 0x01, 0x01, 0x01, 0x01,
            0x01, 0x01, 0x01, 0x01, 0x01,
            0xFF, 0xC0, 0x00, 0x11,
            0x08, 0x00, 0x0A, 0x00, 0x0A, 0x01, 0x01, 0x11,
            0x00, 0x02, 0x11, 0x01, 0x03, 0x11, 0x01,
            0xFF, 0xDA, 0x00, 0x0C,
            0x03, 0x01, 0x00, 0x02, 0x10, 0x03, 0x10, 0x00,
            0x00, 0x01, 0x05, 0x01, 0x01, 0x01, 0x01, 0x01,
            0x01, 0x01, 0x01, 0x01, 0x00, 0x00, 0x00, 0x00,
            0x00, 0x01, 0x01, 0x01, 0x01, 0x01, 0x01, 0x01,
            0x01, 0x01, 0x01, 0x00, 0x00, 0x00, 0x00, 0x00,
            0xFF, 0xD9
        ])
        
        with open(file_path, 'wb') as f:
            f.write(jpeg_bytes)
        
        print(f"创建简单JPEG文件: {file_path}")
    
    def create_all_test_files(self) -> Dict[str, str]:
        """
        创建所有测试文件
        
        Returns:
            字典，包含文件名和路径
        """
        files = {}
        
        print("\n创建测试文件...")
        print("-" * 50)
        
        files['docx'] = self.create_test_docx()
        files['xlsx'] = self.create_test_xlsx()
        files['pdf'] = self.create_test_pdf()
        files['jpeg'] = self.create_test_jpeg()
        
        print("-" * 50)
        print(f"成功创建 {len(files)} 个测试文件")
        
        return files
