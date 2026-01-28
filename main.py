from gui import App
import tkinter as tk

if __name__ == "__main__":
    try:
        root = tk.Tk()
        # Set icon if available
        # root.iconbitmap('icon.ico') 
        app = App(root)
        root.mainloop()
    except Exception as e:
        # In a generic windowed app, print might go nowhere, but better than crashing.
        # We could try to show a message box if tk is initialized.
        try:
             import tkinter.messagebox
             tkinter.messagebox.showerror("Fatal Error", f"Failed to start: {e}")
        except:
             pass
