"""
KoboToolbox Data Sync Tool
Main GUI Application using CustomTkinter
"""

import customtkinter as ctk
from tkinter import messagebox, scrolledtext
import tkinter as tk
from typing import Dict, Any, Optional
import json
import threading
from datetime import datetime

from db_handlers import MongoDBHandler, PostgreSQLHandler
from data_utils import (
    format_json, compact_json, parse_json_safe, flatten_dict, unflatten_dict,
    dict_to_xml, xml_to_dict
)


# Configure CustomTkinter appearance
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


class FieldEditorDialog(ctk.CTkToplevel):
    """Dialog for editing a specific field"""
    
    def __init__(self, parent, field_name: str, current_value: str):
        super().__init__(parent)
        
        self.result = None
        self.field_name = field_name
        
        self.title(f"✏️ Editar Campo")
        self.geometry("600x350")
        self.transient(parent)
        self.grab_set()
        
        # Center on parent
        self.update_idletasks()
        x = parent.winfo_x() + (parent.winfo_width() - 600) // 2
        y = parent.winfo_y() + (parent.winfo_height() - 350) // 2
        self.geometry(f"+{x}+{y}")
        
        # Field name label
        self.label = ctk.CTkLabel(self, text=f"Campo: {field_name}", font=("Segoe UI", 16, "bold"))
        self.label.pack(pady=(20, 10), padx=20, anchor="w")
        
        # Text editor
        self.textbox = ctk.CTkTextbox(self, height=180, font=("Consolas", 14))
        self.textbox.pack(pady=10, padx=20, fill="both", expand=True)
        self.textbox.insert("1.0", str(current_value))
        
        # Buttons frame
        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.pack(pady=20, fill="x", padx=20)
        
        self.cancel_btn = ctk.CTkButton(
            btn_frame, text="❌ Cancelar", width=130, height=40,
            font=("Segoe UI", 14),
            fg_color="gray", hover_color="darkgray",
            command=self.on_cancel
        )
        self.cancel_btn.pack(side="left")
        
        self.save_btn = ctk.CTkButton(
            btn_frame, text="💾 Guardar", width=130, height=40,
            font=("Segoe UI", 14, "bold"),
            fg_color="#28a745", hover_color="#218838",
            command=self.on_save
        )
        self.save_btn.pack(side="right")
        
        self.bind("<Escape>", lambda e: self.on_cancel())
    
    def on_save(self):
        self.result = self.textbox.get("1.0", tk.END).strip()
        self.destroy()
    
    def on_cancel(self):
        self.result = None
        self.destroy()


class KoboSyncApp(ctk.CTk):
    """Main application window"""
    
    def __init__(self):
        super().__init__()
        
        # Window configuration
        self.title("Editor de Datos KoboToolbox")
        self.geometry("1400x900")
        self.minsize(1200, 700)
        
        # Database handlers
        self.mongo_handler = MongoDBHandler()
        self.pg_handler = PostgreSQLHandler()
        
        # Current data
        self.current_mongo_data: Optional[Dict[str, Any]] = None
        self.current_pg_data: Optional[Dict[str, Any]] = None
        self.current_id: Optional[int] = None
        self.modified_fields: Dict[str, Any] = {}
        
        # Build UI
        self._create_widgets()
        self._connect_databases()
    
    def _create_widgets(self):
        """Create all UI widgets"""
        
        # Top bar
        self._create_top_bar()
        
        # Main content area
        self.main_frame = ctk.CTkFrame(self)
        self.main_frame.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        
        # Left panel - Search and fields list
        self._create_left_panel()
        
        # Right panel - Data viewers
        self._create_right_panel()
        
        # Bottom bar - Actions and status
        self._create_bottom_bar()
    
    def _create_top_bar(self):
        """Create the top bar with search"""
        top_frame = ctk.CTkFrame(self, height=60)
        top_frame.pack(fill="x", padx=10, pady=10)
        top_frame.pack_propagate(False)
        
        # Title
        title_label = ctk.CTkLabel(
            top_frame, 
            text="Editor de Datos KoboToolbox",
            font=("Segoe UI", 24, "bold")
        )
        title_label.pack(side="left", padx=20)
        
        # Search section
        search_frame = ctk.CTkFrame(top_frame, fg_color="transparent")
        search_frame.pack(side="right", padx=20)
        
        ctk.CTkLabel(search_frame, text="ID:", font=("Segoe UI", 16, "bold")).pack(side="left", padx=(0, 10))
        
        self.search_entry = ctk.CTkEntry(
            search_frame, 
            width=180, 
            height=40,
            placeholder_text="Ingrese ID",
            font=("Segoe UI", 16)
        )
        self.search_entry.pack(side="left", padx=(0, 10))
        self.search_entry.bind("<Return>", lambda e: self.search_by_id())
        
        self.search_btn = ctk.CTkButton(
            search_frame,
            text="🔍 Buscar",
            width=120,
            height=40,
            font=("Segoe UI", 14, "bold"),
            command=self.search_by_id
        )
        self.search_btn.pack(side="left")
    
    def _create_left_panel(self):
        """Create left panel with fields list"""
        left_frame = ctk.CTkFrame(self.main_frame, width=500)
        left_frame.pack(side="left", fill="y", padx=(0, 5), pady=5)
        left_frame.pack_propagate(False)
        
        # Header
        header_frame = ctk.CTkFrame(left_frame, fg_color="transparent")
        header_frame.pack(fill="x", padx=10, pady=10)
        
        ctk.CTkLabel(
            header_frame, 
            text="📋 Campos Editables",
            font=("Segoe UI", 18, "bold")
        ).pack(side="left")
        
        # Filter entry
        self.filter_entry = ctk.CTkEntry(
            left_frame,
            placeholder_text="🔎 Filtrar campos...",
            height=35,
            font=("Segoe UI", 14)
        )
        self.filter_entry.pack(fill="x", padx=10, pady=(0, 10))
        self.filter_entry.bind("<KeyRelease>", self._filter_fields)
        
        # Fields list with scrollbar
        self.fields_frame = ctk.CTkScrollableFrame(left_frame)
        self.fields_frame.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        
        # Placeholder text
        self.no_data_label = ctk.CTkLabel(
            self.fields_frame,
            text="Busque un ID para ver los campos",
            font=("Segoe UI", 14),
            text_color="gray"
        )
        self.no_data_label.pack(pady=50)
    
    def _create_right_panel(self):
        """Create right panel with data viewers"""
        right_frame = ctk.CTkFrame(self.main_frame)
        right_frame.pack(side="right", fill="both", expand=True, padx=(5, 0), pady=5)
        
        # Tabs for different views
        self.tabview = ctk.CTkTabview(right_frame)
        self.tabview.pack(fill="both", expand=True, padx=10, pady=10)
        
        # MongoDB tab (read-only)
        self.mongo_tab = self.tabview.add("MongoDB")
        self.mongo_text = ctk.CTkTextbox(self.mongo_tab, font=("Consolas", 13), state="disabled")
        self.mongo_text.pack(fill="both", expand=True, padx=5, pady=5)
        
        # PostgreSQL JSON tab (read-only)
        self.pg_json_tab = self.tabview.add("PostgreSQL JSON")
        self.pg_json_text = ctk.CTkTextbox(self.pg_json_tab, font=("Consolas", 13), state="disabled")
        self.pg_json_text.pack(fill="both", expand=True, padx=5, pady=5)
        
        # PostgreSQL XML tab (read-only)
        self.pg_xml_tab = self.tabview.add("PostgreSQL XML")
        self.pg_xml_text = ctk.CTkTextbox(self.pg_xml_tab, font=("Consolas", 13), state="disabled")
        self.pg_xml_text.pack(fill="both", expand=True, padx=5, pady=5)
        
        # Changes preview tab (read-only)
        self.changes_tab = self.tabview.add("Cambios Pendientes")
        self.changes_text = ctk.CTkTextbox(self.changes_tab, font=("Consolas", 13), state="disabled")
        self.changes_text.pack(fill="both", expand=True, padx=5, pady=5)
    
    def _create_bottom_bar(self):
        """Create bottom bar with actions and status"""
        bottom_frame = ctk.CTkFrame(self, height=110)
        bottom_frame.pack(fill="x", padx=10, pady=(0, 10))
        bottom_frame.pack_propagate(False)
        
        # Status section
        status_frame = ctk.CTkFrame(bottom_frame, fg_color="transparent")
        status_frame.pack(side="left", padx=20, fill="y")
        
        # Connection status indicators
        self.mongo_status = ctk.CTkLabel(
            status_frame,
            text="● MongoDB: Desconectado",
            font=("Segoe UI", 13),
            text_color="red"
        )
        self.mongo_status.pack(anchor="w")
        
        self.pg_status = ctk.CTkLabel(
            status_frame,
            text="● PostgreSQL: Desconectado",
            font=("Segoe UI", 13),
            text_color="red"
        )
        self.pg_status.pack(anchor="w")
        
        self.last_action_label = ctk.CTkLabel(
            status_frame,
            text="",
            font=("Segoe UI", 12),
            text_color="gray"
        )
        self.last_action_label.pack(anchor="w", pady=(5, 0))
        
        # Developer credit
        dev_credit = ctk.CTkLabel(
            status_frame,
            text="Desarrollado por Diener Chang",
            font=("Segoe UI", 11, "italic"),
            text_color="#888888"
        )
        dev_credit.pack(anchor="w", pady=(8, 0))
        
        # Action buttons
        btn_frame = ctk.CTkFrame(bottom_frame, fg_color="transparent")
        btn_frame.pack(side="right", padx=20)
        
        self.reconnect_btn = ctk.CTkButton(
            btn_frame,
            text="🔌 Reconectar",
            width=140,
            height=38,
            font=("Segoe UI", 13),
            fg_color="gray",
            hover_color="darkgray",
            command=self._connect_databases
        )
        self.reconnect_btn.pack(side="left", padx=5)
        
        self.clear_changes_btn = ctk.CTkButton(
            btn_frame,
            text="🧹 Limpiar Cambios",
            width=160,
            height=38,
            font=("Segoe UI", 13),
            fg_color="#6c757d",
            hover_color="#5a6268",
            command=self._clear_changes
        )
        self.clear_changes_btn.pack(side="left", padx=5)
        
        self.delete_btn = ctk.CTkButton(
            btn_frame,
            text="🗑️ Eliminar Registro",
            width=160,
            height=38,
            font=("Segoe UI", 13),
            fg_color="#dc3545",
            hover_color="#c82333",
            command=self._delete_record
        )
        self.delete_btn.pack(side="left", padx=5)
        
        self.sync_btn = ctk.CTkButton(
            btn_frame,
            text="✅ Sincronizar Cambios",
            width=180,
            height=38,
            font=("Segoe UI", 13, "bold"),
            fg_color="#28a745",
            hover_color="#218838",
            command=self._sync_changes
        )
        self.sync_btn.pack(side="left", padx=5)
    
    def _connect_databases(self):
        """Connect to both databases"""
        def connect():
            # Connect to MongoDB
            success, msg = self.mongo_handler.connect()
            self.after(0, lambda: self._update_mongo_status(success, msg))
            
            # Connect to PostgreSQL
            success, msg = self.pg_handler.connect()
            self.after(0, lambda: self._update_pg_status(success, msg))
        
        threading.Thread(target=connect, daemon=True).start()
    
    def _update_mongo_status(self, success: bool, message: str):
        if success:
            self.mongo_status.configure(text="● MongoDB: Conectado", text_color="green")
        else:
            self.mongo_status.configure(text=f"● MongoDB: Error", text_color="red")
        self._log_action(message)
    
    def _update_pg_status(self, success: bool, message: str):
        if success:
            self.pg_status.configure(text="● PostgreSQL: Conectado", text_color="green")
        else:
            self.pg_status.configure(text=f"● PostgreSQL: Error", text_color="red")
        self._log_action(message)
    
    def _log_action(self, message: str):
        """Log an action to the status bar"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.last_action_label.configure(text=f"[{timestamp}] {message}")
    
    def search_by_id(self):
        """Search for a record by ID in both databases"""
        try:
            instance_id = int(self.search_entry.get().strip())
        except ValueError:
            messagebox.showerror("Error", "Por favor ingrese un ID válido (número)")
            return
        
        self.current_id = instance_id
        self._log_action(f"Buscando ID: {instance_id}...")
        
        def search():
            # Search in MongoDB
            mongo_data = self.mongo_handler.find_by_id(instance_id)
            
            # Search in PostgreSQL
            pg_data = self.pg_handler.find_by_id(instance_id)
            
            self.after(0, lambda: self._display_search_results(mongo_data, pg_data))
        
        threading.Thread(target=search, daemon=True).start()
    
    def _display_search_results(self, mongo_data: Optional[Dict], pg_data: Optional[Dict]):
        """Display search results in the UI"""
        self.current_mongo_data = mongo_data
        self.current_pg_data = pg_data
        self.modified_fields = {}
        
        # Update MongoDB tab
        if mongo_data:
            self._set_textbox_content(self.mongo_text, format_json(mongo_data))
            self._log_action(f"MongoDB: Encontrado registro con _id: {mongo_data.get('_id')}")
        else:
            self._set_textbox_content(self.mongo_text, "No se encontró registro en MongoDB")
            self._log_action("MongoDB: No se encontró registro")
        
        # Update PostgreSQL JSON tab
        if pg_data:
            pg_json = parse_json_safe(pg_data.get('json', '{}'))
            if pg_json:
                self._set_textbox_content(self.pg_json_text, format_json(pg_json))
            else:
                self._set_textbox_content(self.pg_json_text, pg_data.get('json', 'Sin datos JSON'))
            self._log_action(f"PostgreSQL: Encontrado registro con id: {pg_data.get('id')}")
        else:
            self._set_textbox_content(self.pg_json_text, "No se encontró registro en PostgreSQL")
            self._log_action("PostgreSQL: No se encontró registro")
        
        # Update PostgreSQL XML tab
        if pg_data:
            self._set_textbox_content(self.pg_xml_text, pg_data.get('xml', 'Sin datos XML'))
        else:
            self._set_textbox_content(self.pg_xml_text, "No se encontró registro en PostgreSQL")
        
        # Populate fields list (based on MongoDB as source of truth)
        self._populate_fields_list()
        
        # Clear changes tab
        self._update_changes_preview()
    
    def _set_textbox_content(self, textbox, content: str):
        """Helper to set content in a disabled textbox"""
        textbox.configure(state="normal")
        textbox.delete("1.0", tk.END)
        textbox.insert("1.0", content)
        textbox.configure(state="disabled")
    
    def _populate_fields_list(self):
        """Populate the fields list from MongoDB data"""
        # Clear existing widgets
        for widget in self.fields_frame.winfo_children():
            widget.destroy()
        
        if not self.current_mongo_data:
            self.no_data_label = ctk.CTkLabel(
                self.fields_frame,
                text="No hay datos para mostrar",
                font=("Roboto", 12),
                text_color="gray"
            )
            self.no_data_label.pack(pady=50)
            return
        
        # Use simple flatten that preserves field names (don't interpret / as separator)
        flat_data = self._simple_flatten(self.current_mongo_data)
        self.flat_fields = flat_data
        
        for key, value in flat_data.items():
            self._create_field_row(key, value)
    
    def _simple_flatten(self, data: Dict[str, Any], parent_key: str = '') -> Dict[str, Any]:
        """
        Flatten a dictionary without interpreting / as separator.
        Handles arrays with index notation like Actividades[0].field
        """
        items = {}
        for k, v in data.items():
            # Build the key path using . as separator for actual nesting
            new_key = f"{parent_key}.{k}" if parent_key else k
            
            if isinstance(v, dict):
                # Recursively flatten nested dicts
                items.update(self._simple_flatten(v, new_key))
            elif isinstance(v, list):
                # For arrays, flatten each element with index notation
                for i, item in enumerate(v):
                    if isinstance(item, dict):
                        # Flatten the dict inside the array
                        items.update(self._simple_flatten(item, f"{new_key}[{i}]"))
                    else:
                        items[f"{new_key}[{i}]"] = item
            else:
                items[new_key] = v
        return items
    
    def _apply_changes_to_dict(self, data: Dict[str, Any], changes: Dict[str, Any]) -> Dict[str, Any]:
        """
        Apply changes to a nested dictionary using dot notation paths.
        E.g., changes = {"Datos_Generales/Finca": "NEW_VALUE"} 
        will update data["Datos_Generales/Finca"] = "NEW_VALUE"
        """
        import copy
        result = copy.deepcopy(data)
        
        for key_path, new_value in changes.items():
            # Split by . to navigate nested structure
            keys = key_path.split('.')
            current = result
            
            # Navigate to the parent of the target key
            for key in keys[:-1]:
                if key in current:
                    current = current[key]
                else:
                    # Path doesn't exist, skip
                    break
            else:
                # Update the final key
                final_key = keys[-1]
                if final_key in current:
                    current[final_key] = new_value
        
        return result
    
    def _replace_json_values(self, json_string: str, changes: Dict[str, Any]) -> str:
        """
        Replace values directly in JSON string without parsing.
        This preserves ALL original content and structure.
        Handles both regular fields and fields inside arrays.
        """
        import re
        
        if not json_string or not json_string.strip():
            return json_string
        
        result = json_string
        
        for key_path, new_value in changes.items():
            # Get the original value from flat_fields to do exact replacement
            original_value = self.flat_fields.get(key_path, None)
            if original_value is None:
                continue
            
            # Check if this is an array field (contains [n])
            if '[' in key_path:
                # For array fields like "Actividades[0].Actividades/Field"
                # Extract just the field name after the last dot
                parts = key_path.split('.')
                json_key = parts[-1] if len(parts) > 1 else key_path
            else:
                json_key = key_path
            
            # Escape special regex characters
            original_escaped = re.escape(str(original_value))
            
            # Pattern: "key": "old_value" for string values
            pattern_str = rf'("{re.escape(json_key)}":\s*"){original_escaped}(")'
            replacement_str = rf'\g<1>{new_value}\g<2>'
            result_new = re.sub(pattern_str, replacement_str, result, count=1)
            
            if result_new != result:
                result = result_new
            else:
                # Try number pattern (no quotes around value)
                pattern_num = rf'("{re.escape(json_key)}":\s*){original_escaped}([,\}}\]])'
                replacement_num = rf'\g<1>{new_value}\g<2>'
                result = re.sub(pattern_num, replacement_num, result, count=1)
        
        return result
    
    def _replace_xml_values(self, xml_string: str, changes: Dict[str, Any]) -> str:
        """
        Replace values directly in XML string without parsing.
        This preserves ALL original content and structure.
        Handles both regular fields and fields inside arrays.
        """
        import re
        
        if not xml_string or not xml_string.strip():
            return xml_string
        
        result = xml_string
        
        for key_path, new_value in changes.items():
            # Get the original value to do exact replacement
            original_value = self.flat_fields.get(key_path, None)
            if original_value is None:
                continue
            
            # Remove array index notation [n] and get just the field name
            # "Actividades[0].Actividades/Field" -> get "Field"
            clean_path = re.sub(r'\[\d+\]', '', key_path)  # Remove [n]
            parts = clean_path.replace('.', '/').split('/')
            tag_name = parts[-1]  # Get the last part as tag name
            
            # Pattern: <TagName>old_value</TagName>
            original_escaped = re.escape(str(original_value))
            pattern = rf'(<{re.escape(tag_name)}>){original_escaped}(</{re.escape(tag_name)}>)'
            replacement = rf'\g<1>{new_value}\g<2>'
            
            result = re.sub(pattern, replacement, result, count=1)
        
        return result
    
    def _create_field_row(self, key: str, value: Any):
        """Create a row for a field in the list"""
        row_frame = ctk.CTkFrame(self.fields_frame, fg_color="transparent")
        row_frame.pack(fill="x", pady=3)
        
        # Edit button (pack first to ensure it's visible)
        edit_btn = ctk.CTkButton(
            row_frame,
            text="Editar",
            width=60,
            height=28,
            font=("Segoe UI", 11),
            command=lambda k=key, v=value: self._edit_field(k, v)
        )
        edit_btn.pack(side="right", padx=(5, 0))
        
        # Field name
        name_label = ctk.CTkLabel(
            row_frame,
            text=key[:35] + "..." if len(key) > 35 else key,
            font=("Segoe UI", 12),
            anchor="w",
            width=200
        )
        name_label.pack(side="left", padx=(0, 5))
        
        # Value preview
        value_str = str(value)[:25] + "..." if len(str(value)) > 25 else str(value)
        value_label = ctk.CTkLabel(
            row_frame,
            text=value_str,
            font=("Consolas", 11),
            text_color="lightblue",
            anchor="w"
        )
        value_label.pack(side="left", fill="x", expand=True, padx=5)
        
        # Store reference for filtering
        row_frame.field_key = key
        row_frame.field_value = value
    
    def _filter_fields(self, event=None):
        """Filter fields list based on search"""
        filter_text = self.filter_entry.get().lower()
        
        for widget in self.fields_frame.winfo_children():
            if hasattr(widget, 'field_key'):
                if filter_text in widget.field_key.lower() or filter_text in str(widget.field_value).lower():
                    widget.pack(fill="x", pady=2)
                else:
                    widget.pack_forget()
    
    def _edit_field(self, key: str, current_value: Any):
        """Open dialog to edit a field"""
        dialog = FieldEditorDialog(self, key, current_value)
        self.wait_window(dialog)
        
        if dialog.result is not None and dialog.result != str(current_value):
            # Store the modification
            self.modified_fields[key] = dialog.result
            self._update_changes_preview()
            self._log_action(f"Campo modificado: {key}")
            
            # Update the value label in the list
            for widget in self.fields_frame.winfo_children():
                if hasattr(widget, 'field_key') and widget.field_key == key:
                    for child in widget.winfo_children():
                        if isinstance(child, ctk.CTkLabel) and child.cget("text_color") == "lightblue":
                            new_value_str = str(dialog.result)[:30] + "..." if len(str(dialog.result)) > 30 else str(dialog.result)
                            child.configure(text=new_value_str, text_color="yellow")
                            break
                    break
    
    def _update_changes_preview(self):
        """Update the changes preview tab"""
        if not self.modified_fields:
            self._set_textbox_content(self.changes_text, "No hay cambios pendientes")
            return
        
        preview = f"=== Cambios Pendientes para ID: {self.current_id} ===\n\n"
        preview += f"Total de campos modificados: {len(self.modified_fields)}\n\n"
        
        for key, value in self.modified_fields.items():
            original = self.flat_fields.get(key, "N/A")
            preview += f"Campo: {key}\n"
            preview += f"   Original: {original}\n"
            preview += f"   Nuevo:    {value}\n\n"
        
        self._set_textbox_content(self.changes_text, preview)
    
    def _clear_changes(self):
        """Clear all pending changes"""
        if not self.modified_fields:
            messagebox.showinfo("Info", "No hay cambios que limpiar")
            return
        
        if messagebox.askyesno("Confirmar", "¿Desea limpiar todos los cambios pendientes?"):
            self.modified_fields = {}
            self._update_changes_preview()
            self._populate_fields_list()
            self._log_action("Cambios limpiados")
    
    def _sync_changes(self):
        """Synchronize changes to all databases"""
        if not self.modified_fields:
            messagebox.showinfo("Info", "No hay cambios para sincronizar")
            return
        
        if not self.current_id:
            messagebox.showerror("Error", "No hay un registro seleccionado")
            return
        
        confirm_msg = f"¿Sincronizar {len(self.modified_fields)} campo(s) en:\n"
        confirm_msg += "• MongoDB\n• PostgreSQL (JSON)\n• PostgreSQL (XML)?"
        
        if not messagebox.askyesno("Confirmar Sincronización", confirm_msg):
            return
        
        self._log_action("Sincronizando cambios...")
        
        def sync():
            results = []
            
            # 1. Update MongoDB - uses $set which only updates specific values
            # Convert array notation [n] to MongoDB dot notation .n.
            mongo_updates = {}
            for key, value in self.modified_fields.items():
                # Convert "Actividades[0].Actividades/Field" to "Actividades.0.Actividades/Field"
                import re
                mongo_key = re.sub(r'\[(\d+)\]', r'.\1', key)
                mongo_updates[mongo_key] = value
            
            success, msg = self.mongo_handler.update_document(
                self.current_id, 
                mongo_updates
            )
            results.append(msg)
            
            # 2. Update PostgreSQL JSON and XML - DIRECT TEXT REPLACEMENT (no parsing)
            if self.current_pg_data:
                # Get current JSON string from PostgreSQL
                current_json_str = self.current_pg_data.get('json', '{}')
                # Replace values directly in the JSON string
                new_json = self._replace_json_values(current_json_str, self.modified_fields)
                
                # Get current XML string from PostgreSQL 
                current_xml_str = self.current_pg_data.get('xml', '')
                # Replace values directly in the XML string
                new_xml = self._replace_xml_values(current_xml_str, self.modified_fields)
                
                success, msg = self.pg_handler.update_json_and_xml(
                    self.current_id, 
                    new_json, 
                    new_xml
                )
                results.append(msg)
            
            self.after(0, lambda: self._sync_complete(results))
        
        threading.Thread(target=sync, daemon=True).start()
    
    def _sync_complete(self, results: list):
        """Handle sync completion"""
        message = "Resultados de la sincronización:\n\n"
        message += "\n".join(results)
        
        messagebox.showinfo("Sincronización Completa", message)
        self._log_action("Sincronización completada")
        
        # Clear changes and refresh
        self.modified_fields = {}
        self.search_by_id()
    
    def _delete_record(self):
        """Delete record from MongoDB and soft-delete from PostgreSQL"""
        if not self.current_id:
            messagebox.showerror("Error", "No hay un registro seleccionado")
            return
        
        confirm_msg = f"¿Eliminar el registro ID: {self.current_id}?\n\n"
        confirm_msg += "Esta acción:\n"
        confirm_msg += "• Eliminará el documento de MongoDB\n"
        confirm_msg += "• Vaciará los campos JSON/XML en PostgreSQL\n\n"
        confirm_msg += "¿Está seguro?"
        
        if not messagebox.askyesno("Confirmar Eliminación", confirm_msg, icon="warning"):
            return
        
        self._log_action("Eliminando registro...")
        
        def delete():
            results = []
            
            # Delete from MongoDB
            success, msg = self.mongo_handler.delete_document(self.current_id)
            results.append(msg)
            
            # Soft delete from PostgreSQL
            success, msg = self.pg_handler.soft_delete(self.current_id)
            results.append(msg)
            
            self.after(0, lambda: self._delete_complete(results))
        
        threading.Thread(target=delete, daemon=True).start()
    
    def _delete_complete(self, results: list):
        """Handle delete completion"""
        message = "Resultados de la eliminación:\n\n"
        message += "\n".join(results)
        
        messagebox.showinfo("Eliminación Completa", message)
        self._log_action("Eliminación completada")
        
        # Clear current data
        self.current_mongo_data = None
        self.current_pg_data = None
        self.current_id = None
        self.modified_fields = {}
        
        # Clear displays
        self._set_textbox_content(self.mongo_text, "")
        self._set_textbox_content(self.pg_json_text, "")
        self._set_textbox_content(self.pg_xml_text, "")
        self._set_textbox_content(self.changes_text, "")
        
        for widget in self.fields_frame.winfo_children():
            widget.destroy()
    
    def on_closing(self):
        """Handle window close"""
        self.mongo_handler.disconnect()
        self.pg_handler.disconnect()
        self.destroy()


def main():
    app = KoboSyncApp()
    app.protocol("WM_DELETE_WINDOW", app.on_closing)
    app.mainloop()


if __name__ == "__main__":
    main()
