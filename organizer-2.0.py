import os
import shutil
import json
from pathlib import Path
from datetime import datetime
from collections import deque
import threading
import customtkinter as ctk
from tkinter import ttk, messagebox, simpledialog, Menu, filedialog

class FileManagerApp:
    def __init__(self, root):
        self.root = root
        self.root.title("File Manager Pro")
        self.root.geometry("900x600")
        ctk.set_appearance_mode("System")
        ctk.set_default_color_theme("blue")

        # Current directory
        self.current_path = Path(os.getcwd())

        # Initialize log with max size (memory optimization)
        self.log = deque(maxlen=1000)  # Keep only last 1000 entries
        self.classification_dict = {"extensions": {}, "keywords": {}}

        # Threading control
        self.cancel_operation = False
        self.current_thread = None

        # Cache for directory listings (performance optimization)
        self.dir_cache = {}
        self.cache_max_age = 5  # seconds

        # Setup GUI
        self.setup_gui()

        # Load initial directory
        self.list_files()

    def log_action(self, action):
        """Log an action with timestamp to both GUI and file with rotation."""
        log_entry = f"{datetime.now():%Y-%m-%d %H:%M:%S}: {action}"
        self.log.append(log_entry)
        self.log_text.delete("1.0", ctk.END)
        self.log_text.insert(ctk.END, "\n".join(list(self.log)[-10:]))  # Show last 10 entries

        # Save to file with rotation (keep file under 1MB)
        log_file = Path("file_manager_log.txt")
        try:
            if log_file.exists() and log_file.stat().st_size > 1_000_000:  # 1MB
                # Rotate log file
                backup = log_file.with_suffix('.txt.old')
                if backup.exists():
                    backup.unlink()
                log_file.rename(backup)

            with open(log_file, "a", encoding='utf-8') as f:
                f.write(log_entry + "\n")
        except Exception:
            pass  # Don't fail if logging fails

    def is_valid_filename(self, filename):
        """Validate filename."""
        invalid_chars = '<>:"/\\|?*'
        return filename and filename.strip() and not any(c in invalid_chars for c in filename)

    def validate_dictionary(self):
        """Validate the classification dictionary for invalid entries."""
        issues = []
        extensions = self.classification_dict.get("extensions", {})
        keywords = self.classification_dict.get("keywords", {})
        
        # Check for invalid entries
        for ext, folder in extensions.items():
            if not ext or not folder or not self.is_valid_filename(folder):
                issues.append(f"Invalid extension or folder name: {ext} -> {folder}")
        for kw, folder in keywords.items():
            if not kw or not folder or not self.is_valid_filename(folder):
                issues.append(f"Invalid keyword or folder name: {kw} -> {folder}")
        
        return issues

    def update_dict_display(self):
        """Update the dictionary display in the Dictionary Manager tab."""
        self.dict_text.delete("1.0", ctk.END)
        dict_str = json.dumps(self.classification_dict, indent=2)
        self.dict_text.insert(ctk.END, dict_str)

    def setup_gui(self):
        """Set up the CustomTkinter GUI with tabs."""
        # Tabview for File Manager and Dictionary Manager
        self.tabview = ctk.CTkTabview(self.root)
        self.tabview.pack(padx=10, pady=10, fill=ctk.BOTH, expand=True)
        self.tabview.add("File Manager")
        self.tabview.add("Dictionary Manager")

        # --- File Manager Tab ---
        file_frame = self.tabview.tab("File Manager")

        # URL Navigation
        url_frame = ctk.CTkFrame(file_frame)
        url_frame.pack(fill=ctk.X, pady=5)
        self.url_entry = ctk.CTkEntry(
            url_frame, 
            placeholder_text="Enter directory path", 
            height=35
        )
        self.url_entry.pack(side=ctk.LEFT, expand=True, fill=ctk.X, padx=5)
        ctk.CTkButton(
            url_frame, 
            text="Go", 
            command=self.navigate_to_url, 
            width=100
        ).pack(side=ctk.LEFT, padx=5)

        # Current Directory Label
        self.path_label = ctk.CTkLabel(
            file_frame, 
            text=f"Current Directory: {self.current_path}", 
            font=("Arial", 14, "bold")
        )
        self.path_label.pack(pady=5, anchor="w")

        # Navigation Frame
        nav_frame = ctk.CTkFrame(file_frame)
        nav_frame.pack(fill=ctk.X, pady=5)
        ctk.CTkButton(
            nav_frame, 
            text="Go Up", 
            command=self.go_up, 
            width=100
        ).pack(side=ctk.LEFT, padx=5)
        ctk.CTkButton(
            nav_frame, 
            text="Refresh", 
            command=self.list_files, 
            width=100
        ).pack(side=ctk.LEFT, padx=5)

        # File/Directory Creation Frame
        create_frame = ctk.CTkFrame(file_frame)
        create_frame.pack(fill=ctk.X, pady=5)
        self.new_item_entry = ctk.CTkEntry(
            create_frame, 
            placeholder_text="Enter file or directory name", 
            height=35
        )
        self.new_item_entry.pack(side=ctk.LEFT, expand=True, fill=ctk.X, padx=5)
        ctk.CTkButton(
            create_frame, 
            text="Create File", 
            command=self.create_file, 
            width=120
        ).pack(side=ctk.LEFT, padx=5)
        ctk.CTkButton(
            create_frame, 
            text="Create Directory", 
            command=self.create_directory, 
            width=120
        ).pack(side=ctk.LEFT, padx=5)

        # Organize Files Frame
        organize_frame = ctk.CTkFrame(file_frame)
        organize_frame.pack(fill=ctk.X, pady=5)
        ctk.CTkButton(
            organize_frame, 
            text="Organize by Extension", 
            command=self.organize_by_extension, 
            width=120
        ).pack(side=ctk.LEFT, padx=5)
        ctk.CTkButton(
            organize_frame, 
            text="Organize by Dictionary", 
            command=self.organize_by_dictionary, 
            width=120
        ).pack(side=ctk.LEFT, padx=5)

        # File List (Treeview)
        self.file_tree = ctk.CTkFrame(file_frame)
        self.treeview = ttk.Treeview(
            self.file_tree, 
            columns=("Name", "Type"), 
            show="headings", 
            height=10
        )
        self.treeview.heading("Name", text="Name")
        self.treeview.heading("Type", text="Type")
        self.treeview.column("Name", width=400)
        self.treeview.column("Type", width=100)
        self.treeview.pack(expand=True, fill=ctk.BOTH, padx=5, pady=5)
        self.file_tree.pack(expand=True, fill=ctk.BOTH, pady=5)
        self.treeview.bind("<Double-1>", self.on_item_double_click)
        self.treeview.bind("<Button-3>", self.show_context_menu)

        # Context Menu
        self.context_menu = Menu(self.root, tearoff=0)
        self.context_menu.add_command(label="Delete", command=self.delete_item)
        self.context_menu.add_command(label="Rename", command=self.rename_item)

        # Log Display
        self.log_text = ctk.CTkTextbox(
            file_frame, 
            height=120, 
            font=("Arial", 12)
        )
        self.log_text.pack(fill=ctk.X, padx=5, pady=5)

        # --- Dictionary Manager Tab ---
        dict_frame = self.tabview.tab("Dictionary Manager")
        
        # Dictionary Display
        self.dict_text = ctk.CTkTextbox(
            dict_frame, 
            height=200, 
            font=("Arial", 12)
        )
        self.dict_text.pack(fill=ctk.BOTH, expand=True, padx=5, pady=5)
        self.update_dict_display()

        # Dictionary Controls
        dict_control_frame = ctk.CTkFrame(dict_frame)
        dict_control_frame.pack(fill=ctk.X, pady=5)
        ctk.CTkButton(
            dict_control_frame, 
            text="Add Entry", 
            command=self.add_dict_entry, 
            width=120
        ).pack(side=ctk.LEFT, padx=5)
        ctk.CTkButton(
            dict_control_frame, 
            text="Import JSON", 
            command=self.import_dict, 
            width=120
        ).pack(side=ctk.LEFT, padx=5)
        ctk.CTkButton(
            dict_control_frame, 
            text="Export JSON", 
            command=self.export_dict, 
            width=120
        ).pack(side=ctk.LEFT, padx=5)
        ctk.CTkButton(
            dict_control_frame, 
            text="Validate Dictionary", 
            command=self.validate_and_display, 
            width=120
        ).pack(side=ctk.LEFT, padx=5)

    def navigate_to_url(self):
        """Navigate to the directory specified in the URL field."""
        path = self.url_entry.get().strip()
        if not path:
            messagebox.showerror("Error", "Please enter a directory path.")
            self.log_action("Error: Empty directory path.")
            return
        try:
            new_path = Path(path).resolve()
            if new_path.is_dir():
                self.current_path = new_path
                self.list_files()
                self.url_entry.delete(0, ctk.END)
            else:
                messagebox.showerror("Error", "Invalid directory path.")
                self.log_action(f"Error: Invalid directory path '{path}'.")
        except Exception as e:
            messagebox.showerror("Error", f"Error navigating to path: {e}")
            self.log_action(f"Error navigating to path: {e}")

    def show_context_menu(self, event):
        """Show right-click context menu."""
        item = self.treeview.identify_row(event.y)
        if item:
            self.treeview.selection_set(item)
            self.context_menu.post(event.x_root, event.y_root)

    def list_files(self):
        """List files and directories with optimized performance using os.scandir."""
        try:
            # Clear existing items
            for item in self.treeview.get_children():
                self.treeview.delete(item)

            # Use os.scandir for better performance
            items = []
            with os.scandir(self.current_path) as entries:
                for entry in entries:
                    try:
                        item_type = "Directory" if entry.is_dir() else "File"
                        items.append((entry.name, item_type))
                    except (PermissionError, OSError):
                        continue  # Skip inaccessible items

            # Sort: directories first, then files, both alphabetically
            items.sort(key=lambda x: (x[1] != "Directory", x[0].lower()))

            # Insert into treeview
            for name, item_type in items:
                self.treeview.insert("", ctk.END, values=(name, item_type))

            self.path_label.configure(text=f"Current Directory: {self.current_path}")
            self.log_action(f"Listed directory '{self.current_path}' ({len(items)} items)")

        except FileNotFoundError:
            messagebox.showerror("Error", "Directory does not exist.")
            self.log_action("Error: Directory does not exist.")
        except PermissionError:
            messagebox.showerror("Error", "No permission to access directory.")
            self.log_action("Error: No permission to access directory.")
        except Exception as e:
            messagebox.showerror("Error", f"Error listing files: {e}")
            self.log_action(f"Error listing files: {e}")

    def go_up(self):
        """Navigate to parent directory."""
        parent = self.current_path.parent
        if parent != self.current_path:
            self.current_path = parent
            self.list_files()

    def create_file(self):
        """Create a new file."""
        filename = self.new_item_entry.get().strip()
        if not self.is_valid_filename(filename):
            messagebox.showerror("Error", "Invalid filename.")
            self.log_action("Error: Invalid filename.")
            return
            
        filepath = self.current_path / filename
        try:
            if filepath.exists():
                messagebox.showerror("Error", "File already exists.")
                self.log_action(f"Error: File '{filename}' already exists.")
            else:
                with open(filepath, 'w', encoding='utf-8') as f:
                    f.write("File created by File Manager.\n")
                self.log_action(f"File '{filename}' created in '{self.current_path}'")
                self.list_files()
                self.new_item_entry.delete(0, ctk.END)
        except PermissionError:
            messagebox.showerror("Error", "No permission to create file.")
            self.log_action("Error: No permission to create file.")
        except Exception as e:
            messagebox.showerror("Error", f"Error creating file: {e}")
            self.log_action(f"Error creating file: {e}")

    def create_directory(self):
        """Create a new directory."""
        dirname = self.new_item_entry.get().strip()
        if not self.is_valid_filename(dirname):
            messagebox.showerror("Error", "Invalid directory name.")
            self.log_action("Error: Invalid directory name.")
            return
            
        dirpath = self.current_path / dirname
        try:
            if dirpath.exists():
                messagebox.showerror("Error", "Directory already exists.")
                self.log_action(f"Error: Directory '{dirname}' already exists.")
            else:
                dirpath.mkdir()
                self.log_action(f"Directory '{dirname}' created in '{self.current_path}'")
                self.list_files()
                self.new_item_entry.delete(0, ctk.END)
        except PermissionError:
            messagebox.showerror("Error", "No permission to create directory.")
            self.log_action("Error: No permission to create directory.")
        except Exception as e:
            messagebox.showerror("Error", f"Error creating directory: {e}")
            self.log_action(f"Error creating directory: {e}")

    def delete_item(self):
        """Delete selected file or directory."""
        selected = self.treeview.selection()
        if not selected:
            messagebox.showwarning("Warning", "No item selected.")
            return
            
        item = self.treeview.item(selected[0])["values"]
        item_name, item_type = item
        filepath = self.current_path / item_name
        
        if messagebox.askyesno("Confirm", f"Are you sure you want to delete '{item_name}'?"):
            try:
                if item_type == "Directory":
                    shutil.rmtree(filepath)
                    self.log_action(f"Directory '{item_name}' deleted from '{self.current_path}'")
                else:
                    filepath.unlink()
                    self.log_action(f"File '{item_name}' deleted from '{self.current_path}'")
                self.list_files()
            except FileNotFoundError:
                messagebox.showerror("Error", "Item does not exist.")
                self.log_action(f"Error: Item '{item_name}' does not exist.")
            except PermissionError:
                messagebox.showerror("Error", "No permission to delete item.")
                self.log_action("Error: No permission to delete item.")
            except Exception as e:
                messagebox.showerror("Error", f"Error deleting item: {e}")
                self.log_action(f"Error deleting item: {e}")

    def rename_item(self):
        """Rename selected file or directory."""
        selected = self.treeview.selection()
        if not selected:
            messagebox.showwarning("Warning", "No item selected.")
            return
            
        item = self.treeview.item(selected[0])["values"]
        old_name = item[0]
        new_name = simpledialog.askstring("Rename", f"Enter new name for '{old_name}':", parent=self.root)
        
        if new_name and self.is_valid_filename(new_name):
            old_path = self.current_path / old_name
            new_path = self.current_path / new_name
            try:
                if new_path.exists():
                    messagebox.showerror("Error", "Name already exists.")
                    self.log_action(f"Error: Name '{new_name}' already exists.")
                else:
                    old_path.rename(new_path)
                    self.log_action(f"Renamed '{old_name}' to '{new_name}' in '{self.current_path}'")
                    self.list_files()
            except PermissionError:
                messagebox.showerror("Error", "No permission to rename item.")
                self.log_action("Error: No permission to rename item.")
            except Exception as e:
                messagebox.showerror("Error", f"Error renaming item: {e}")
                self.log_action(f"Error renaming item: {e}")
        elif new_name:
            messagebox.showerror("Error", "Invalid name.")
            self.log_action("Error: Invalid name for rename.")

    def on_item_double_click(self, event):
        """Navigate to directory on double-click."""
        selected = self.treeview.selection()
        if not selected:
            return
            
        item = self.treeview.item(selected[0])["values"]
        if item[1] == "Directory":
            self.current_path = self.current_path / item[0]
            self.list_files()

    def organize_by_extension(self):
        """Organize files by extension into folders with threading and progress."""
        default_folders = {
            "txt": "Text", "pdf": "PDFs", "jpg": "Images", "png": "Images",
            "jpeg": "Images", "gif": "Images", "bmp": "Images", "svg": "Images",
            "doc": "Documents", "docx": "Documents", "odt": "Documents",
            "xls": "Spreadsheets", "xlsx": "Spreadsheets", "csv": "Spreadsheets",
            "mp3": "Audio", "wav": "Audio", "flac": "Audio", "aac": "Audio",
            "mp4": "Videos", "avi": "Videos", "mkv": "Videos", "mov": "Videos",
            "zip": "Archives", "rar": "Archives", "7z": "Archives", "tar": "Archives",
            "py": "Code", "js": "Code", "html": "Code", "css": "Code",
            "java": "Code", "cpp": "Code", "c": "Code", "h": "Code"
        }

        if not messagebox.askyesno("Confirm", "Organize all files by extension in this directory?"):
            return

        self._organize_files_threaded(default_folders, by_extension=True)

    def organize_by_dictionary(self):
        """Organize files using the classification dictionary with threading."""
        issues = self.validate_dictionary()
        if issues:
            if messagebox.askyesno(
                "Dictionary Issues",
                "Dictionary has issues:\n" + "\n".join(issues[:5]) + "\nDo you want to edit the dictionary?",
            ):
                self.tabview.set("Dictionary Manager")
                return

        if not messagebox.askyesno("Confirm", "Organize all files by dictionary rules?"):
            return

        self._organize_files_threaded(None, by_extension=False)

    def _organize_files_threaded(self, default_folders, by_extension=True):
        """Internal method to organize files in a separate thread."""
        self.cancel_operation = False

        # Create progress window
        progress_window = ctk.CTkToplevel(self.root)
        progress_window.title("Organizing Files...")
        progress_window.geometry("400x200")
        progress_window.transient(self.root)
        progress_window.grab_set()

        progress_label = ctk.CTkLabel(progress_window, text="Scanning files...", font=("Arial", 12))
        progress_label.pack(pady=20)

        progress_bar = ctk.CTkProgressBar(progress_window, width=350)
        progress_bar.pack(pady=10)
        progress_bar.set(0)

        status_label = ctk.CTkLabel(progress_window, text="", font=("Arial", 10))
        status_label.pack(pady=10)

        cancel_button = ctk.CTkButton(
            progress_window,
            text="Cancel",
            command=lambda: setattr(self, 'cancel_operation', True),
            fg_color="red"
        )
        cancel_button.pack(pady=10)

        def organize_worker():
            moved_count = 0
            error_count = 0
            skipped_count = 0

            try:
                # Collect files first using optimized scandir
                files_to_process = []
                with os.scandir(self.current_path) as entries:
                    for entry in entries:
                        if entry.is_file():
                            files_to_process.append(Path(entry.path))

                total = len(files_to_process)

                for index, file_path in enumerate(files_to_process, 1):
                    if self.cancel_operation:
                        self.root.after(0, lambda: status_label.configure(text="Operation cancelled"))
                        break

                    try:
                        folder_name = None

                        if by_extension:
                            # Organize by extension
                            ext = file_path.suffix.lower().lstrip('.')
                            if ext:
                                folder_name = default_folders.get(ext, "Others")
                        else:
                            # Organize by dictionary - check keywords first
                            for keyword, folder in self.classification_dict.get("keywords", {}).items():
                                if keyword.lower() in file_path.name.lower():
                                    folder_name = folder
                                    break

                            # If no keyword match, check extension
                            if not folder_name:
                                ext = file_path.suffix.lower().lstrip('.')
                                folder_name = self.classification_dict.get("extensions", {}).get(ext)

                        if folder_name:
                            folder_path = self.current_path / folder_name
                            folder_path.mkdir(exist_ok=True)

                            # Handle duplicates by adding counter
                            dest_path = folder_path / file_path.name
                            counter = 1
                            while dest_path.exists():
                                stem = file_path.stem
                                dest_path = folder_path / f"{stem}_{counter}{file_path.suffix}"
                                counter += 1

                            shutil.move(str(file_path), str(dest_path))
                            moved_count += 1
                            self.log_action(f"Moved '{file_path.name}' to '{folder_name}'")
                        else:
                            skipped_count += 1

                        # Update progress
                        progress = index / total
                        self.root.after(0, lambda p=progress: progress_bar.set(p))
                        self.root.after(0, lambda i=index, t=total, n=file_path.name:
                                      progress_label.configure(text=f"Processing {i}/{t}: {n[:30]}..."))

                    except (PermissionError, OSError) as e:
                        error_count += 1
                        self.log_action(f"Error moving '{file_path.name}': {e}")
                        continue

            except Exception as e:
                self.root.after(0, lambda: messagebox.showerror("Error", f"Organization failed: {e}"))
                self.log_action(f"Organization error: {e}")
                self.root.after(0, progress_window.destroy)
                return

            # Complete
            def finish():
                progress_window.destroy()
                self.list_files()
                result_msg = f"Organization complete!\n\nMoved: {moved_count}\nSkipped: {skipped_count}\nErrors: {error_count}"
                messagebox.showinfo("Complete", result_msg)
                self.log_action(f"Organization complete: {moved_count} moved, {skipped_count} skipped, {error_count} errors")

            self.root.after(0, finish)

        # Start worker thread
        self.current_thread = threading.Thread(target=organize_worker, daemon=True)
        self.current_thread.start()

    def add_dict_entry(self):
        """Add a new entry to the classification dictionary."""
        type_choice = simpledialog.askstring(
            "Entry Type", 
            "Enter type (extension/keyword):", 
            parent=self.root
        )
        if type_choice and type_choice.lower() in ["extension", "keyword"]:
            key = simpledialog.askstring(
                "Key", 
                f"Enter {type_choice} (e.g., 'txt' or 'invoice'):", 
                parent=self.root
            )
            folder = simpledialog.askstring(
                "Folder", 
                "Enter destination folder name:", 
                parent=self.root
            )
            if key and folder and self.is_valid_filename(folder):
                if type_choice.lower() == "extension":
                    self.classification_dict["extensions"][key.lower()] = folder
                else:
                    self.classification_dict["keywords"][key.lower()] = folder
                self.update_dict_display()
                self.log_action(f"Added {type_choice} entry: {key} -> {folder}")
            else:
                messagebox.showerror("Error", "Invalid key or folder name.")
                self.log_action("Error: Invalid key or folder name.")
        else:
            messagebox.showerror("Error", "Invalid entry type.")
            self.log_action("Error: Invalid entry type.")

    def import_dict(self):
        """Import dictionary from JSON file."""
        file_path = filedialog.askopenfilename(
            filetypes=[("JSON files", "*.json")], 
            parent=self.root
        )
        if file_path:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    new_dict = json.load(f)
                if isinstance(new_dict, dict) and "extensions" in new_dict and "keywords" in new_dict:
                    self.classification_dict = new_dict
                    self.update_dict_display()
                    self.log_action(f"Imported dictionary from '{file_path}'")
                    messagebox.showinfo("Success", "Dictionary imported successfully.")
                else:
                    messagebox.showerror("Error", "Invalid dictionary format.")
                    self.log_action("Error: Invalid dictionary format.")
            except Exception as e:
                messagebox.showerror("Error", f"Error importing dictionary: {e}")
                self.log_action(f"Error importing dictionary: {e}")

    def export_dict(self):
        """Export dictionary to JSON file."""
        file_path = filedialog.asksaveasfilename(
            defaultextension=".json", 
            filetypes=[("JSON files", "*.json")], 
            parent=self.root
        )
        if file_path:
            try:
                with open(file_path, 'w', encoding='utf-8') as f:
                    json.dump(self.classification_dict, f, indent=2)
                self.log_action(f"Exported dictionary to '{file_path}'")
                messagebox.showinfo("Success", "Dictionary exported successfully.")
            except Exception as e:
                messagebox.showerror("Error", f"Error exporting dictionary: {e}")
                self.log_action(f"Error exporting dictionary: {e}")

    def validate_and_display(self):
        """Validate dictionary and display results."""
        issues = self.validate_dictionary()
        if issues:
            messagebox.showwarning("Dictionary Issues", "Issues found:\n" + "\n".join(issues))
            self.log_action("Dictionary validation failed: " + "; ".join(issues))
        else:
            messagebox.showinfo("Success", "Dictionary is valid.")
            self.log_action("Dictionary validated successfully.")

if __name__ == "__main__":
    root = ctk.CTk()
    app = FileManagerApp(root)
    root.mainloop()
