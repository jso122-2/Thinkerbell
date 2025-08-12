#!/usr/bin/env python3
"""
Document Generator Module for Thinkerbell

Handles template selection, document generation, and style application.
Uses existing FAISS index for template matching and generates DOCX/PDF outputs.
"""

import os
import json
import uuid
import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple

import numpy as np
from sentence_transformers import SentenceTransformer

# Document generation
from docx import Document
from docx.shared import Inches, Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.shared import qn

# Style profiles and templates
import json

logger = logging.getLogger(__name__)

class DocumentGenerator:
    """Main document generator class"""
    
    def __init__(self, 
                 model_path: str = "sentence-transformers/all-MiniLM-L6-v2",
                 style_profiles_dir: str = "style_profiles",
                 artifacts_dir: str = "artifacts/generated"):
        self.model_path = model_path
        self.style_profiles_dir = Path(style_profiles_dir)
        self.artifacts_dir = Path(artifacts_dir)
        
        # Components
        self.model = None
        self.faiss_index = None
        self.template_mapping = {}
        self.style_profiles = {}
        
        # Default style profile
        self.default_style = {
            "font_name": "Calibri",
            "font_size": 11,
            "heading1_size": 14,
            "heading2_size": 12,
            "line_spacing": 1.15,
            "margins": {"top": 2.0, "bottom": 2.0, "left": 2.0, "right": 2.0},
            "table_style": "Table Grid"
        }
        
        # Create directories
        self.artifacts_dir.mkdir(parents=True, exist_ok=True)
        
    async def initialize(self) -> bool:
        """Initialize the document generator"""
        try:
            logger.info("Initializing document generator...")
            
            # Load sentence transformer model
            try:
                self.model = SentenceTransformer(self.model_path)
                logger.info(f"✅ Loaded model: {self.model_path}")
            except Exception as e:
                logger.warning(f"Failed to load model: {e}")
                self.model = None
            
            # Try to load FAISS index (optional)
            try:
                await self._load_faiss_index()
            except Exception as e:
                logger.warning(f"FAISS index not available: {e}")
            
            # Load style profiles
            self._load_style_profiles()
            
            # Load template mapping
            self._load_template_mapping()
            
            logger.info("✅ Document generator initialized")
            return True
            
        except Exception as e:
            logger.error(f"Document generator initialization failed: {e}")
            return False
    
    async def _load_faiss_index(self):
        """Try to load existing FAISS index"""
        try:
            # Try different possible paths for FAISS indices
            possible_paths = [
                Path("faiss_indices"),
                Path("../faiss_indices"),
                Path("Thinkerbell_template_pipeline/faiss_indices")
            ]
            
            for faiss_dir in possible_paths:
                if faiss_dir.exists():
                    logger.info(f"Found FAISS directory: {faiss_dir}")
                    # TODO: Implement actual FAISS loading when needed
                    break
                    
        except Exception as e:
            logger.warning(f"Could not load FAISS index: {e}")
    
    def _load_style_profiles(self):
        """Load style profiles from disk"""
        try:
            if self.style_profiles_dir.exists():
                for profile_file in self.style_profiles_dir.glob("*.json"):
                    try:
                        with open(profile_file, 'r') as f:
                            profile_data = json.load(f)
                            profile_name = profile_file.stem
                            self.style_profiles[profile_name] = profile_data
                            logger.info(f"Loaded style profile: {profile_name}")
                    except Exception as e:
                        logger.warning(f"Could not load profile {profile_file}: {e}")
                        
            logger.info(f"Loaded {len(self.style_profiles)} style profiles")
            
        except Exception as e:
            logger.warning(f"Could not load style profiles: {e}")
    
    def _load_template_mapping(self):
        """Load template mapping data"""
        try:
            # Create basic template mapping
            self.template_mapping = {
                "template_01_simple": {
                    "name": "Simple Agreement",
                    "style": "simple_fashion",
                    "complexity": "simple"
                },
                "template_02_medium": {
                    "name": "Standard Agreement", 
                    "style": "medium_food",
                    "complexity": "medium"
                },
                "template_03_complex": {
                    "name": "Complex Agreement",
                    "style": "complex_tech", 
                    "complexity": "complex"
                }
            }
            logger.info(f"Loaded {len(self.template_mapping)} template mappings")
            
        except Exception as e:
            logger.warning(f"Could not load template mapping: {e}")
    
    def get_health(self) -> Dict[str, Any]:
        """Get health status"""
        return {
            "ml_available": self.model is not None,
            "main_index_size": 0,  # TODO: Get from FAISS when available
            "bones_index_size": len(self.template_mapping),
            "style_profiles_loaded": len(self.style_profiles)
        }
    
    async def search_templates(self, 
                             query_text: str, 
                             k: int = 5, 
                             filters: Optional[Dict] = None) -> List[Dict[str, Any]]:
        """Search for similar templates"""
        try:
            if not self.model:
                # Fallback to simple template matching
                return self._fallback_template_search(query_text, k)
            
            # Generate embedding for query
            query_embedding = self.model.encode([query_text], normalize_embeddings=True)
            
            # TODO: Use FAISS when available, for now use simple matching
            return self._fallback_template_search(query_text, k)
            
        except Exception as e:
            logger.error(f"Template search failed: {e}")
            return self._fallback_template_search(query_text, k)
    
    def _fallback_template_search(self, query_text: str, k: int) -> List[Dict[str, Any]]:
        """Fallback template search using simple matching"""
        results = []
        query_lower = query_text.lower()
        
        # Simple keyword matching
        for template_id, template_data in self.template_mapping.items():
            score = 0.5  # Base score
            
            # Boost score for matches
            if "simple" in query_lower and template_data["complexity"] == "simple":
                score += 0.3
            elif "complex" in query_lower and template_data["complexity"] == "complex":
                score += 0.3
            elif "standard" in query_lower and template_data["complexity"] == "medium":
                score += 0.3
            
            # Industry matching
            if "fashion" in query_lower and "fashion" in template_data.get("style", ""):
                score += 0.2
            elif "food" in query_lower and "food" in template_data.get("style", ""):
                score += 0.2
            elif "tech" in query_lower and "tech" in template_data.get("style", ""):
                score += 0.2
            
            results.append({
                "sample_id": template_id,
                "template": template_data["name"],
                "score": min(score, 0.95),  # Cap at 0.95
                "path": f"templates/{template_id}",
                "metadata": template_data
            })
        
        # Sort by score and return top k
        results.sort(key=lambda x: x["score"], reverse=True)
        return results[:k]
    
    async def select_template(self, text_fields: Dict[str, Any]) -> Tuple[str, float, Dict[str, Any]]:
        """Select the best template for given content"""
        try:
            # Combine text fields for analysis
            combined_text = f"{text_fields.get('preamble', '')} {text_fields.get('client', '')} {text_fields.get('brand', '')}"
            
            # Search for best match
            search_results = await self.search_templates(combined_text, k=1)
            
            if search_results:
                best_match = search_results[0]
                template_id = best_match["sample_id"]
                confidence = best_match["score"]
                
                # Get style profile
                style_profile = self._get_style_profile(template_id)
                
                return template_id, confidence, style_profile
            else:
                # Default fallback
                return "template_01_simple", 0.5, self._get_style_profile("template_01_simple")
                
        except Exception as e:
            logger.error(f"Template selection failed: {e}")
            return "template_01_simple", 0.5, self._get_style_profile("template_01_simple")
    
    def _get_style_profile(self, template_id: str) -> Dict[str, Any]:
        """Get style profile for template"""
        template_data = self.template_mapping.get(template_id, {})
        style_name = template_data.get("style", "simple_fashion")
        
        # Get style profile or use default
        style_profile = self.style_profiles.get(style_name, {})
        
        # Merge with defaults
        merged_style = self.default_style.copy()
        merged_style.update(style_profile)
        
        return merged_style
    
    async def generate_document(self, form_data: Dict[str, Any]) -> Dict[str, Any]:
        """Generate a complete document"""
        try:
            doc_id = str(uuid.uuid4())
            timestamp = datetime.now()
            
            logger.info(f"Generating document {doc_id}")
            
            # Select template
            template_id, confidence, style_profile = await self.select_template(form_data)
            
            # Generate DOCX
            docx_bytes = self._render_docx(form_data, style_profile)
            
            # Save DOCX file
            docx_filename = f"{doc_id}.docx"
            docx_path = self.artifacts_dir / docx_filename
            with open(docx_path, 'wb') as f:
                f.write(docx_bytes)
            
            # Generate HTML preview
            preview_html = self._generate_html_preview(form_data, style_profile)
            
            # Try to generate PDF (optional)
            pdf_path = None
            try:
                pdf_bytes = self._render_pdf(preview_html)
                if pdf_bytes:
                    pdf_filename = f"{doc_id}.pdf"
                    pdf_path = self.artifacts_dir / pdf_filename
                    with open(pdf_path, 'wb') as f:
                        f.write(pdf_bytes)
            except Exception as e:
                logger.warning(f"PDF generation failed: {e}")
            
            return {
                "id": doc_id,
                "template": {
                    "id": template_id,
                    "name": self.template_mapping.get(template_id, {}).get("name", "Unknown"),
                    "confidence": confidence
                },
                "files": {
                    "docx": f"artifacts/generated/{docx_filename}",
                    "pdf": f"artifacts/generated/{pdf_path.name}" if pdf_path else None
                },
                "preview_html": preview_html,
                "style_profile": style_profile
            }
            
        except Exception as e:
            logger.error(f"Document generation failed: {e}")
            raise
    
    def _render_docx(self, data: Dict[str, Any], style_profile: Dict[str, Any]) -> bytes:
        """Render document as DOCX"""
        doc = Document()
        
        # Set up styles based on profile
        self._apply_document_styles(doc, style_profile)
        
        # Title
        title = doc.add_heading('INFLUENCER AGREEMENT', 0)
        title.alignment = WD_ALIGN_PARAGRAPH.CENTER
        
        # Preamble
        if data.get('preamble'):
            preamble = doc.add_paragraph(data['preamble'])
            preamble.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        
        doc.add_paragraph()  # Spacing
        
        # Commercial Terms Section
        doc.add_heading('Commercial Terms', level=1)
        
        # Create table for commercial terms
        table = doc.add_table(rows=4, cols=2)
        table.style = 'Table Grid'
        
        table.cell(0, 0).text = 'Fee'
        table.cell(0, 1).text = data.get('fee', '')
        
        table.cell(1, 0).text = 'Payment Terms'
        table.cell(1, 1).text = data.get('payment_terms', 'Net 30')
        
        table.cell(2, 0).text = 'Invoice Requirements'
        table.cell(2, 1).text = data.get('invoice_requirements', 'Tax invoice on completion')
        
        table.cell(3, 0).text = 'Campaign'
        table.cell(3, 1).text = f"{data.get('brand', '')} - {data.get('campaign', '')}"
        
        doc.add_paragraph()  # Spacing
        
        # Deliverables Section
        doc.add_heading('Deliverables', level=1)
        deliverables = data.get('deliverables', [])
        if deliverables:
            for deliverable in deliverables:
                doc.add_paragraph(deliverable, style='List Bullet')
        
        doc.add_paragraph()  # Spacing
        
        # Terms & Conditions Section
        doc.add_heading('Terms & Conditions', level=1)
        
        terms_table = doc.add_table(rows=4, cols=2)
        terms_table.style = 'Table Grid'
        
        terms_table.cell(0, 0).text = 'Engagement Period'
        terms_table.cell(0, 1).text = data.get('engagement_term', '')
        
        terms_table.cell(1, 0).text = 'Exclusivity Period'
        terms_table.cell(1, 1).text = data.get('exclusivity_period', '')
        
        terms_table.cell(2, 0).text = 'Territory'
        terms_table.cell(2, 1).text = data.get('territory', '')
        
        terms_table.cell(3, 0).text = 'Usage Term'
        terms_table.cell(3, 1).text = data.get('usage_term', '')
        
        doc.add_paragraph()  # Spacing
        
        # Compliance & Legal
        doc.add_heading('Compliance & Legal', level=1)
        compliance_text = """
        The Influencer agrees to comply with all applicable advertising standards and regulations, 
        including proper disclosure of the commercial relationship. Content must align with brand 
        guidelines and values. Any content requiring approval must be submitted 48 hours prior to posting.
        """
        doc.add_paragraph(compliance_text.strip())
        
        doc.add_paragraph()  # Spacing
        
        # Signature Section
        doc.add_heading('Signatures', level=1)
        
        # Client signature
        client_name = data.get('client', 'Client Name')
        doc.add_paragraph(f"Client: {client_name}")
        doc.add_paragraph("Signature: ____________________    Date: ____________")
        
        doc.add_paragraph()  # Spacing
        
        # Influencer signature
        doc.add_paragraph("Influencer: ____________________")
        doc.add_paragraph("Signature: ____________________    Date: ____________")
        
        # Save to bytes
        from io import BytesIO
        doc_buffer = BytesIO()
        doc.save(doc_buffer)
        doc_buffer.seek(0)
        
        return doc_buffer.getvalue()
    
    def _apply_document_styles(self, doc: Document, style_profile: Dict[str, Any]):
        """Apply styles to document based on profile"""
        try:
            # Set default font
            font_name = style_profile.get("font_name", "Calibri")
            font_size = style_profile.get("font_size", 11)
            
            # Apply to existing styles
            styles = doc.styles
            
            # Normal style
            normal_style = styles['Normal']
            font = normal_style.font
            font.name = font_name
            font.size = Pt(font_size)
            
            # Heading styles
            heading1_style = styles['Heading 1']
            heading1_style.font.name = font_name
            heading1_style.font.size = Pt(style_profile.get("heading1_size", 14))
            
            heading2_style = styles['Heading 2']
            heading2_style.font.name = font_name
            heading2_style.font.size = Pt(style_profile.get("heading2_size", 12))
            
        except Exception as e:
            logger.warning(f"Could not apply document styles: {e}")
    
    def _generate_html_preview(self, data: Dict[str, Any], style_profile: Dict[str, Any]) -> str:
        """Generate HTML preview of the document"""
        font_name = style_profile.get("font_name", "Calibri")
        font_size = style_profile.get("font_size", 11)
        
        html = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <title>Document Preview</title>
            <style>
                body {{
                    font-family: '{font_name}', sans-serif;
                    font-size: {font_size}pt;
                    line-height: 1.15;
                    max-width: 8.5in;
                    margin: 0 auto;
                    padding: 1in;
                    background: white;
                    color: black;
                }}
                h1 {{
                    font-size: {style_profile.get("heading1_size", 14)}pt;
                    font-weight: bold;
                    text-align: center;
                    margin: 20px 0;
                }}
                h2 {{
                    font-size: {style_profile.get("heading2_size", 12)}pt;
                    font-weight: bold;
                    margin: 15px 0 10px 0;
                }}
                table {{
                    width: 100%;
                    border-collapse: collapse;
                    margin: 10px 0;
                }}
                table, th, td {{
                    border: 1px solid black;
                }}
                td, th {{
                    padding: 8px;
                    text-align: left;
                }}
                ul {{
                    margin: 10px 0;
                }}
                .signature-section {{
                    margin-top: 30px;
                }}
            </style>
        </head>
        <body>
            <h1>INFLUENCER AGREEMENT</h1>
            
            <p>{data.get('preamble', '')}</p>
            
            <h2>Commercial Terms</h2>
            <table>
                <tr><td><strong>Fee</strong></td><td>{data.get('fee', '')}</td></tr>
                <tr><td><strong>Payment Terms</strong></td><td>{data.get('payment_terms', 'Net 30')}</td></tr>
                <tr><td><strong>Invoice Requirements</strong></td><td>{data.get('invoice_requirements', 'Tax invoice on completion')}</td></tr>
                <tr><td><strong>Campaign</strong></td><td>{data.get('brand', '')} - {data.get('campaign', '')}</td></tr>
            </table>
            
            <h2>Deliverables</h2>
            <ul>
        """
        
        for deliverable in data.get('deliverables', []):
            html += f"<li>{deliverable}</li>"
        
        html += f"""
            </ul>
            
            <h2>Terms & Conditions</h2>
            <table>
                <tr><td><strong>Engagement Period</strong></td><td>{data.get('engagement_term', '')}</td></tr>
                <tr><td><strong>Exclusivity Period</strong></td><td>{data.get('exclusivity_period', '')}</td></tr>
                <tr><td><strong>Territory</strong></td><td>{data.get('territory', '')}</td></tr>
                <tr><td><strong>Usage Term</strong></td><td>{data.get('usage_term', '')}</td></tr>
            </table>
            
            <h2>Compliance & Legal</h2>
            <p>The Influencer agrees to comply with all applicable advertising standards and regulations, 
            including proper disclosure of the commercial relationship. Content must align with brand 
            guidelines and values. Any content requiring approval must be submitted 48 hours prior to posting.</p>
            
            <div class="signature-section">
                <h2>Signatures</h2>
                <p><strong>Client:</strong> {data.get('client', 'Client Name')}</p>
                <p>Signature: ____________________&nbsp;&nbsp;&nbsp;&nbsp;Date: ____________</p>
                <br>
                <p><strong>Influencer:</strong> ____________________</p>
                <p>Signature: ____________________&nbsp;&nbsp;&nbsp;&nbsp;Date: ____________</p>
            </div>
        </body>
        </html>
        """
        
        return html
    
    def _render_pdf(self, html_content: str) -> Optional[bytes]:
        """Render HTML to PDF using weasyprint (optional)"""
        try:
            import weasyprint
            
            pdf_bytes = weasyprint.HTML(string=html_content).write_pdf()
            return pdf_bytes
            
        except ImportError:
            logger.info("weasyprint not available, skipping PDF generation")
            return None
        except Exception as e:
            logger.warning(f"PDF generation failed: {e}")
            return None
