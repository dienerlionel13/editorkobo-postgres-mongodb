"""
Data conversion utilities for JSON and XML
"""

import json
import re
from typing import Dict, Any, Optional
import xml.etree.ElementTree as ET
from xml.dom import minidom


def dict_to_xml(data: Dict[str, Any], root_name: str = "data") -> str:
    """Convert a dictionary to XML string"""
    
    def _dict_to_xml_element(parent: ET.Element, data: Any, key: str = None):
        if isinstance(data, dict):
            if key:
                elem = ET.SubElement(parent, _sanitize_tag(key))
            else:
                elem = parent
            for k, v in data.items():
                if not k.startswith('_'):  # Skip internal fields
                    _dict_to_xml_element(elem, v, k)
        elif isinstance(data, list):
            for item in data:
                _dict_to_xml_element(parent, item, key)
        else:
            if key:
                elem = ET.SubElement(parent, _sanitize_tag(key))
                elem.text = str(data) if data is not None else ""
    
    root = ET.Element(root_name)
    
    if isinstance(data, dict):
        for key, value in data.items():
            if not key.startswith('_'):  # Skip internal fields like _id, _attachments
                _dict_to_xml_element(root, value, key)
    
    # Return compact XML (single line, no formatting)
    xml_str = ET.tostring(root, encoding='unicode')
    return xml_str


def _sanitize_tag(tag: str) -> str:
    """Sanitize a string to be a valid XML tag"""
    # Replace invalid characters with underscores
    tag = re.sub(r'[^\w\-.]', '_', str(tag))
    # Ensure it doesn't start with a number
    if tag and tag[0].isdigit():
        tag = '_' + tag
    return tag or '_empty'


def xml_to_dict(xml_string: str) -> Dict[str, Any]:
    """Convert XML string to dictionary"""
    try:
        root = ET.fromstring(xml_string)
        return _element_to_dict(root)
    except ET.ParseError as e:
        return {"_parse_error": str(e)}


def _element_to_dict(element: ET.Element) -> Dict[str, Any]:
    """Convert an XML element to dictionary"""
    result = {}
    
    # Handle element text
    if element.text and element.text.strip():
        if len(element) == 0:  # No children
            return element.text.strip()
    
    # Handle children
    for child in element:
        child_data = _element_to_dict(child)
        
        if child.tag in result:
            # Convert to list if multiple elements with same tag
            if not isinstance(result[child.tag], list):
                result[child.tag] = [result[child.tag]]
            result[child.tag].append(child_data)
        else:
            result[child.tag] = child_data
    
    return result if result else (element.text.strip() if element.text else "")


def format_json(data: Any) -> str:
    """Format data as pretty JSON string (for display)"""
    return json.dumps(data, indent=2, ensure_ascii=False, default=str)


def compact_json(data: Any) -> str:
    """Format data as compact JSON string (for database storage)"""
    return json.dumps(data, ensure_ascii=False, separators=(',', ':'), default=str)


def parse_json_safe(json_string: str) -> Optional[Dict[str, Any]]:
    """Safely parse JSON string"""
    try:
        return json.loads(json_string)
    except json.JSONDecodeError:
        return None


def update_nested_dict(data: Dict[str, Any], key_path: str, new_value: Any) -> Dict[str, Any]:
    """
    Update a value in a nested dictionary using dot notation path
    Example: update_nested_dict(data, "Datos_Generales/Finca", "NEW_VALUE")
    """
    keys = key_path.replace('/', '.').split('.')
    current = data
    
    for key in keys[:-1]:
        if key in current:
            current = current[key]
        else:
            return data  # Path not found, return unchanged
    
    if keys[-1] in current:
        current[keys[-1]] = new_value
    
    return data


def flatten_dict(data: Dict[str, Any], parent_key: str = '', sep: str = '/') -> Dict[str, Any]:
    """
    Flatten a nested dictionary
    Example: {"a": {"b": 1}} -> {"a/b": 1}
    """
    items = []
    for k, v in data.items():
        new_key = f"{parent_key}{sep}{k}" if parent_key else k
        if isinstance(v, dict):
            items.extend(flatten_dict(v, new_key, sep).items())
        elif isinstance(v, list):
            for i, item in enumerate(v):
                if isinstance(item, dict):
                    items.extend(flatten_dict(item, f"{new_key}[{i}]", sep).items())
                else:
                    items.append((f"{new_key}[{i}]", item))
        else:
            items.append((new_key, v))
    return dict(items)


def unflatten_dict(data: Dict[str, Any], sep: str = '/') -> Dict[str, Any]:
    """
    Unflatten a dictionary back to nested structure
    Example: {"a/b": 1} -> {"a": {"b": 1}}
    """
    result = {}
    
    for key, value in data.items():
        keys = key.split(sep)
        current = result
        
        for i, k in enumerate(keys[:-1]):
            # Handle array notation
            if '[' in k:
                base_key = k.split('[')[0]
                idx = int(k.split('[')[1].rstrip(']'))
                
                if base_key not in current:
                    current[base_key] = []
                
                while len(current[base_key]) <= idx:
                    current[base_key].append({})
                
                current = current[base_key][idx]
            else:
                if k not in current:
                    current[k] = {}
                current = current[k]
        
        final_key = keys[-1]
        if '[' in final_key:
            base_key = final_key.split('[')[0]
            idx = int(final_key.split('[')[1].rstrip(']'))
            
            if base_key not in current:
                current[base_key] = []
            
            while len(current[base_key]) <= idx:
                current[base_key].append(None)
            
            current[base_key][idx] = value
        else:
            current[final_key] = value
    
    return result
