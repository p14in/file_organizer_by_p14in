import os
import shutil
from pathlib import Path
import customtkinter as tk
from tkinter import filedialog, messagebox
import threading

def move_files_by_extension(src_folder, progress_callback=None):
    """Organize files by extension with optimized performance and error handling."""
    src_path = Path(src_folder)
    moved_count = 0
    error_count = 0

    # Use os.scandir for better performance
    try:
        # First pass: count files for progress tracking
        files_to_process = [entry for entry in os.scandir(src_folder) if entry.is_file()]
        total_files = len(files_to_process)

        for index, entry in enumerate(files_to_process, 1):
            try:
                file_path = Path(entry.path)
                extension = file_path.suffix.lower()

                if extension:
                    extension = extension[1:]  # Remove the dot from extension
                    dest_folder = src_path / extension
                    dest_folder.mkdir(exist_ok=True)

                    # Handle duplicate files by adding counter
                    dest_file = dest_folder / file_path.name
                    counter = 1
                    while dest_file.exists():
                        stem = file_path.stem
                        dest_file = dest_folder / f"{stem}_{counter}{file_path.suffix}"
                        counter += 1

                    shutil.move(str(file_path), str(dest_file))
                    moved_count += 1

                    if progress_callback:
                        progress_callback(index, total_files, file_path.name)

            except (PermissionError, OSError) as e:
                error_count += 1
                if progress_callback:
                    progress_callback(index, total_files, f"Error: {entry.name}")
                continue

    except PermissionError:
        raise Exception("No permission to access the folder")
    except Exception as e:
        raise Exception(f"Error organizing files: {str(e)}")

    return moved_count, error_count

def update_progress(current, total, filename):
    """Update progress in the UI."""
    progress_text = f"Processing {current}/{total}: {filename[:40]}"
    status_label.configure(text=progress_text)
    root.update_idletasks()

def browse_folder():
    """Browse and organize folder with threading for non-blocking UI."""
    folder_path = filedialog.askdirectory()
    if folder_path:
        # Disable button during processing
        browse_button.configure(state="disabled", text="Processing...")
        status_label.configure(text="Starting organization...")

        def organize_thread():
            try:
                moved, errors = move_files_by_extension(folder_path, update_progress)
                # Update UI from main thread
                root.after(0, lambda: on_complete(moved, errors))
            except Exception as e:
                root.after(0, lambda: on_error(str(e)))

        def on_complete(moved, errors):
            browse_button.configure(state="normal", text="Organize Folder by Extension")
            msg = f"Organization complete!\nFiles moved: {moved}"
            if errors > 0:
                msg += f"\nErrors: {errors}"
            status_label.configure(text=msg)
            messagebox.showinfo("Complete", msg)

        def on_error(error_msg):
            browse_button.configure(state="normal", text="Organize Folder by Extension")
            status_label.configure(text=f"Error: {error_msg}")
            messagebox.showerror("Error", error_msg)

        # Start organizing in separate thread
        thread = threading.Thread(target=organize_thread, daemon=True)
        thread.start()

# Create the main window
root = tk.CTk()
root.title("File Organizer by Extension")

# Set appearance
tk.set_appearance_mode("System")
tk.set_default_color_theme("blue")

# Create GUI elements
frame = tk.CTkFrame(root)
frame.pack(padx=20, pady=20, fill="both", expand=True)

label = tk.CTkLabel(
    frame,
    text="This will organize files into folders by extension\nUse with caution!",
    font=("Arial", 14, "bold"),
    text_color="orange"
)
label.pack(pady=20)

info_label = tk.CTkLabel(
    frame,
    text="• Files will be moved to folders named by their extension\n"
         "• Duplicate files will be renamed automatically\n"
         "• Files without extensions will not be moved",
    font=("Arial", 11),
    justify="left"
)
info_label.pack(pady=10)

browse_button = tk.CTkButton(
    frame,
    text="Organize Folder by Extension",
    command=browse_folder,
    height=40,
    font=("Arial", 14, "bold")
)
browse_button.pack(pady=20)

status_label = tk.CTkLabel(
    frame,
    text="Click the button to select a folder",
    font=("Arial", 12)
)
status_label.pack(pady=10)

# Set the window size and position centered
width = 600
height = 400
root.update_idletasks()
x = (root.winfo_screenwidth() // 2) - (width // 2)
y = (root.winfo_screenheight() // 2) - (height // 2)
root.geometry(f'{width}x{height}+{x}+{y}')

# Set minimum window size
root.minsize(500, 350)

# Start the GUI event loop
root.mainloop()
