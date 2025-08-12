"""
Flask backend server for Thinkerbell API.
"""

import logging
from typing import Dict, Any, Optional
from flask import Flask, request, jsonify
from flask_cors import CORS
import json

from .semantic_bridge import SemanticBridge
from ..config.settings import Settings

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize Flask app
app = Flask(__name__)
CORS(app)

# Initialize settings and bridge
settings = Settings()
semantic_bridge = SemanticBridge()


@app.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint."""
    try:
        result = semantic_bridge.health_check()
        return jsonify(result)
    except Exception as e:
        logger.error(f"Health check error: {e}")
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@app.route('/api/process', methods=['POST'])
def process_document():
    """Process a single document."""
    try:
        data = request.get_json()
        
        if not data or 'text' not in data:
            return jsonify({
                "success": False,
                "error": "Missing 'text' field in request"
            }), 400
        
        text = data['text']
        template_name = data.get('template_name')
        
        result = semantic_bridge.process_document(text, template_name)
        
        if result['success']:
            return jsonify(result)
        else:
            return jsonify(result), 500
            
    except Exception as e:
        logger.error(f"Error processing document: {e}")
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@app.route('/api/classify', methods=['POST'])
def classify_document():
    """Classify document type."""
    try:
        data = request.get_json()
        
        if not data or 'text' not in data:
            return jsonify({
                "success": False,
                "error": "Missing 'text' field in request"
            }), 400
        
        text = data['text']
        result = semantic_bridge.classify_document(text)
        
        if result['success']:
            return jsonify(result)
        else:
            return jsonify(result), 500
            
    except Exception as e:
        logger.error(f"Error classifying document: {e}")
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@app.route('/api/semantic-analysis', methods=['POST'])
def get_semantic_analysis():
    """Get semantic analysis of document."""
    try:
        data = request.get_json()
        
        if not data or 'text' not in data:
            return jsonify({
                "success": False,
                "error": "Missing 'text' field in request"
            }), 400
        
        text = data['text']
        result = semantic_bridge.get_semantic_analysis(text)
        
        if result['success']:
            return jsonify(result)
        else:
            return jsonify(result), 500
            
    except Exception as e:
        logger.error(f"Error getting semantic analysis: {e}")
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@app.route('/api/validate-business-logic', methods=['POST'])
def validate_business_logic():
    """Validate business logic of extracted information."""
    try:
        data = request.get_json()
        
        if not data or 'extracted_info' not in data:
            return jsonify({
                "success": False,
                "error": "Missing 'extracted_info' field in request"
            }), 400
        
        extracted_info = data['extracted_info']
        result = semantic_bridge.validate_business_logic(extracted_info)
        
        if result['success']:
            return jsonify(result)
        else:
            return jsonify(result), 500
            
    except Exception as e:
        logger.error(f"Error validating business logic: {e}")
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@app.route('/api/templates', methods=['GET'])
def get_templates():
    """Get available templates."""
    try:
        result = semantic_bridge.get_available_templates()
        
        if result['success']:
            return jsonify(result)
        else:
            return jsonify(result), 500
            
    except Exception as e:
        logger.error(f"Error getting templates: {e}")
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@app.route('/api/pipeline-info', methods=['GET'])
def get_pipeline_info():
    """Get pipeline information."""
    try:
        result = semantic_bridge.get_pipeline_info()
        
        if result['success']:
            return jsonify(result)
        else:
            return jsonify(result), 500
            
    except Exception as e:
        logger.error(f"Error getting pipeline info: {e}")
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@app.route('/api/batch-process', methods=['POST'])
def batch_process():
    """Process multiple documents."""
    try:
        data = request.get_json()
        
        if not data or 'documents' not in data:
            return jsonify({
                "success": False,
                "error": "Missing 'documents' field in request"
            }), 400
        
        documents = data['documents']
        
        if not isinstance(documents, list):
            return jsonify({
                "success": False,
                "error": "'documents' must be a list"
            }), 400
        
        result = semantic_bridge.process_batch(documents)
        
        if result['success']:
            return jsonify(result)
        else:
            return jsonify(result), 500
            
    except Exception as e:
        logger.error(f"Error processing batch: {e}")
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@app.route('/api/validate-document', methods=['POST'])
def validate_document():
    """Validate document without full processing."""
    try:
        data = request.get_json()
        
        if not data or 'text' not in data:
            return jsonify({
                "success": False,
                "error": "Missing 'text' field in request"
            }), 400
        
        text = data['text']
        result = semantic_bridge.pipeline.validate_document(text)
        
        return jsonify({
            "success": True,
            "data": result
        })
        
    except Exception as e:
        logger.error(f"Error validating document: {e}")
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@app.errorhandler(404)
def not_found(error):
    """Handle 404 errors."""
    return jsonify({
        "success": False,
        "error": "Endpoint not found"
    }), 404


@app.errorhandler(500)
def internal_error(error):
    """Handle 500 errors."""
    return jsonify({
        "success": False,
        "error": "Internal server error"
    }), 500


def main():
    """Main function to run the server."""
    try:
        # Create necessary directories
        settings.create_directories()
        
        # Start server
        app.run(
            host=settings.API_HOST,
            port=settings.API_PORT,
            debug=settings.API_DEBUG
        )
    except Exception as e:
        logger.error(f"Failed to start server: {e}")
        raise


if __name__ == '__main__':
    main() 