#!/usr/bin/python3

from tkinter import *
from tkinter import messagebox
from tkinter import ttk
from tkinter import filedialog
from json import load, dump
from copy import deepcopy
from ftplib import FTP
from datetime import datetime
from os import execv, remove
from pathlib import Path
from queue import Empty, SimpleQueue
import sys
from threading import Thread

from TrinamicSilentMotor import GPIO, TrinamicSilentMotor
from ConfigFiles import ConfigFiles
from Microstepping import DIVISIONS


root = Tk()

root.winfo_toplevel().title("Motors and FTP settings")

hardware = ConfigFiles("hardwarecfg.json")
ftp = ConfigFiles("ftp.json")

if "saveMode" not in hardware:
    hardware["saveMode"] = "ftp"
    hardware["localFilePath"] = "/media"

server = StringVar(root)
server.set(ftp["server"])
user = StringVar(root)
user.set(ftp["user"])
passwd = StringVar(root)
passwd.set(ftp["passwd"])
path = StringVar(root)
path.set(ftp["path"])
localFilePath = StringVar(root)
localFilePath.set(hardware["localFilePath"])

feeder = BooleanVar(root)
feeder.set(hardware["feeder"]["invert"])

filmdrive = BooleanVar(root)
filmdrive.set(hardware["filmdrive"]["invert"])

pickup = BooleanVar(root)
pickup.set(hardware["pickup"]["invert"])

saveMode = StringVar(root)
saveMode.set(hardware["saveMode"])


def modeChangeHandler(event):
    val = str(event)
    hardware["saveMode"] = val
    if val == "ftp":
        serverBox.configure(state="normal", fg="black")
        userBox.configure(state="normal", fg="black")
        passwdBox.configure(state="normal", fg="black")
        pathBox.configure(state="normal", fg="black")
        testButton.configure(state="normal", fg="black")
        filePathButton.configure(state="disabled", fg="grey")
    elif val == "local":
        serverBox.configure(state="disabled", fg="grey")
        userBox.configure(state="disabled", fg="grey")
        passwdBox.configure(state="disabled", fg="grey")
        pathBox.configure(state="disabled", fg="grey")
        testButton.configure(state="disabled", fg="grey")
        filePathButton.configure(state="normal", fg="black")


def getTheFileDialog():
    oldLocalPath = hardware["localFilePath"]
    newLocalPath = str(filedialog.askdirectory(initialdir=oldLocalPath, mustexist=True))
    print('We got "{}"'.format(newLocalPath))
    # why sometimes we click Cancel in askdirectory,
    # it returns "" and other times "()" eludes me...
    if newLocalPath != "" and newLocalPath != "()":
        hardware["localFilePath"] = newLocalPath
        filePathButton.configure(text=newLocalPath)


miniFrame = Frame(root, highlightbackground="black", highlightthickness=1)
miniFrame.pack(side="top", fill="x")
saveModeSelect = OptionMenu(
    miniFrame, saveMode, "ftp", "local", command=modeChangeHandler
)
saveModeSelect.pack(side="right")
Label(miniFrame, text="Export Mode:", anchor="e").pack(side="right")


miniFrame = Frame(root, highlightbackground="black", highlightthickness=1)
miniFrame.pack(side="top", fill="x")
serverBox = Entry(miniFrame, textvariable=server)
serverBox.pack(side="right")
Label(miniFrame, text="ftp server address:", anchor="e").pack(side="right")

miniFrame = Frame(root, highlightbackground="black", highlightthickness=1)
miniFrame.pack(side="top", fill="x")
userBox = Entry(miniFrame, textvariable=user)
userBox.pack(side="right")
Label(miniFrame, text="username:", anchor="e").pack(side="right")

miniFrame = Frame(root, highlightbackground="black", highlightthickness=1)
miniFrame.pack(side="top", fill="x")
passwdBox = Entry(miniFrame, textvariable=passwd)
passwdBox.pack(side="right")
Label(miniFrame, text="password:", anchor="e").pack(side="right")

miniFrame = Frame(root, highlightbackground="black", highlightthickness=1)
miniFrame.pack(side="top", fill="x")
pathBox = Entry(miniFrame, textvariable=path)
pathBox.pack(side="right")
Label(miniFrame, text="ftp path:", anchor="e").pack(side="right")

miniFrame = Frame(root, highlightbackground="black", highlightthickness=1)
miniFrame.pack(side="top", fill="x")
filePathButton = Button(
    miniFrame, text=hardware["localFilePath"], command=getTheFileDialog
)
filePathButton.pack(side="left")


def testFTP():
    name = datetime.now().strftime("%Y%m%d%H%M%S%f")
    try:
        conn = FTP(server.get())
        conn.login(user=user.get(), passwd=passwd.get())
        if path.get() != "" and path.get() != ".":
            conn.cwd(path.get())
        conn.mkd(name)
        conn.cwd(name)
        with open("/dev/shm/0000.txt", "wt") as h:
            h.write(name)
            h.close()
        with open("/dev/shm/0000.txt", "rb") as h:
            conn.storbinary("STOR 0000.txt", h)
            h.close()
        remove("/dev/shm/0000.txt")
        conn.delete("0000.txt")
        conn.close()
        conn = FTP(server.get())
        conn.login(user=user.get(), passwd=passwd.get())
        if path.get() != "" and path.get() != ".":
            conn.cwd(path.get())
        conn.rmd(name)
        conn.close()
        messagebox.showinfo("SUCCESS", "It seems to work")
    except Exception as e:
        messagebox.showerror("Error", e)


miniFrame = Frame(root, highlightbackground="black", highlightthickness=1)
miniFrame.pack(side="top", fill="x")
testButton = Button(miniFrame, text="Test FTP settings", command=testFTP)
testButton.pack(side="left")


def testFeeder():
    cfg = deepcopy(hardware["feeder"])
    cfg["invert"] = feeder.get()
    m = TrinamicSilentMotor(cfg)
    m.setDirection("cw")
    m.blindMove(2000)
    messagebox.showinfo(
        "FEEDER PLATEAU", "The feeder plateau should have turned clockwise"
    )


def testFilmdrive():
    cfg = deepcopy(hardware["filmdrive"])
    cfg["invert"] = filmdrive.get()
    m = TrinamicSilentMotor(cfg)
    m.setDirection("cw")
    m.blindMove(2000)
    messagebox.showinfo(
        "THE SKATEBOARD WHEEL",
        "The skateboard wheel should have turned counter-clockwise",
    )


def testPickup():
    cfg = deepcopy(hardware["pickup"])
    cfg["invert"] = pickup.get()
    m = TrinamicSilentMotor(cfg)
    m.setDirection("cw")
    m.blindMove(2000)
    messagebox.showinfo(
        "PICKUP PLATEAU", "The pickup plateau should have turned clockwise"
    )


def calibration_label(name):
    division = hardware[name].get("microstepping")
    return f"Calibrate (1/{division})" if division in DIVISIONS else "Calibrate…"


def calibrate_motor(name, invert, button):
    dialog = Toplevel(root)
    dialog.title(f"Calibrate {name}")
    dialog.transient(root)
    dialog.grab_set()

    panel = ttk.Frame(dialog, padding=12)
    panel.pack(fill="both", expand=True)
    ttk.Label(
        panel,
        text="Remove the film and reel. Mark the motor shaft and watch how far the mark turns.",
        wraplength=365,
    ).pack(anchor="w", pady=(0, 8))

    status = StringVar(dialog, "")
    ttk.Label(panel, textvariable=status, wraplength=365).pack(anchor="w")
    # With 1600 pulses and a 200-step motor, turns = 8 / division.
    rotations = {
        "Choose what you saw": 0,
        "One full turn": 8,
        "Half a turn": 16,
        "A quarter turn": -1,
        "Two full turns": 4,
        "Four full turns": 2,
        "Did not move / another amount": -2,
    }
    rotation = StringVar(dialog, next(iter(rotations)))
    inputs = ttk.Frame(panel)
    inputs.pack(fill="x", pady=6)
    ttk.Label(inputs, text="How far did the mark turn?").pack(anchor="w")
    rotation_field = ttk.Combobox(inputs, textvariable=rotation, values=tuple(rotations), state="disabled")
    rotation_field.pack(fill="x")
    controls = ttk.Frame(panel)
    controls.pack(fill="x")

    completed = False
    busy = False
    outcome = SimpleQueue()

    def update_result(*_):
        if not completed or busy:
            return
        measured = rotations[rotation.get()]
        use.configure(state="normal" if measured > 0 else "disabled")
        if measured > 0:
            status.set(f"Driver setting: 1/{measured} step")
        elif measured == -1:
            status.set("Check that you marked the shaft of a 1.8° motor. A quarter turn cannot be identified in this test.")
        elif measured == -2:
            status.set("No driver setting identified. Check that the motor can turn freely and repeat the test.")
        else:
            status.set("")

    def close():
        if not busy:
            dialog.destroy()

    def keep_result():
        measured = rotations[rotation.get()]
        if completed and measured > 0 and not busy:
            hardware[name]["microstepping"] = measured
            hardware[name].setdefault("profileMicrostepping", measured)
            button.configure(text=calibration_label(name))
            close()

    def read_outcome():
        nonlocal busy, completed
        try:
            error = outcome.get_nowait()
        except Empty:
            dialog.after(50, read_outcome)
            return
        busy = False
        completed = error is None
        run.configure(state="normal")
        cancel.configure(state="normal")
        if completed:
            rotation_field.configure(state="readonly")
            rotation_field.focus_set()
            update_result()
        else:
            status.set(str(error))

    def run_test():
        nonlocal busy, completed
        busy = True
        completed = False
        rotation.set(next(iter(rotations)))
        rotation_field.configure(state="disabled")
        for control in (run, use, cancel):
            control.configure(state="disabled")
        cfg = deepcopy(hardware[name])
        cfg["invert"] = invert.get()
        status.set("Watch the mark until the motor stops…")

        def move():
            try:
                motor = TrinamicSilentMotor(cfg, start_enabled=False)
                motor.calibrationMove()
            except Exception as error:
                outcome.put(error)
            else:
                outcome.put(None)

        Thread(target=move).start()
        dialog.after(50, read_outcome)

    run = ttk.Button(controls, text="Start test", command=run_test)
    run.pack(side="left")
    cancel = ttk.Button(controls, text="Cancel", command=close)
    cancel.pack(side="right")
    use = ttk.Button(controls, text="Use result", command=keep_result, state="disabled")
    use.pack(side="right")
    rotation.trace_add("write", update_result)
    dialog.protocol("WM_DELETE_WINDOW", close)


def add_calibration_button(parent, name, invert):
    button = ttk.Button(parent, text=calibration_label(name))
    button.configure(command=lambda: calibrate_motor(name, invert, button))
    button.pack(side="left")


miniFrame = Frame(root, highlightbackground="black", highlightthickness=1)
miniFrame.pack(side="top", fill="x")
Button(miniFrame, text="Test Motor", command=testFeeder).pack(side="left")
feederCheck = Checkbutton(miniFrame, variable=feeder, text="feeder invert")
feederCheck.pack(side="left")
add_calibration_button(miniFrame, "feeder", feeder)

miniFrame = Frame(root, highlightbackground="black", highlightthickness=1)
miniFrame.pack(side="top", fill="x")
Button(miniFrame, text="Test Motor", command=testFilmdrive).pack(side="left")
filmdriveCheck = Checkbutton(miniFrame, variable=filmdrive, text="main drive invert")
filmdriveCheck.pack(side="left")
add_calibration_button(miniFrame, "filmdrive", filmdrive)

miniFrame = Frame(root, highlightbackground="black", highlightthickness=1)
miniFrame.pack(side="top", fill="x")
Button(miniFrame, text="Test Motor", command=testPickup).pack(side="left")
pickupCheck = Checkbutton(miniFrame, variable=pickup, text="pickup invert")
pickupCheck.pack(side="left")
add_calibration_button(miniFrame, "pickup", pickup)


def saveExit():
    ftp["server"] = server.get()
    if " " in ftp["server"]:
        print("WARNING: SPACE CHARACTER DETECTED IN THE SERVER NAME")
    ftp["user"] = user.get()
    if " " in ftp["user"]:
        print("WARNING: SPACE CHARACTER DETECTED IN THE USER NAME")
    ftp["passwd"] = passwd.get()
    if " " in ftp["passwd"]:
        print("WARNING: SPACE CHARACTER DETECTED IN THE PASSWORD")
    ftp["path"] = path.get()
    if " " in ftp["path"]:
        print("WARNING: SPACE CHARACTER DETECTED IN THE PATH")
    ftp.save()
    hardware["feeder"]["invert"] = feeder.get()
    hardware["filmdrive"]["invert"] = filmdrive.get()
    hardware["pickup"]["invert"] = pickup.get()
    hardware.save()
    root.destroy()


miniFrame = Frame(root, highlightbackground="black", highlightthickness=1)
miniFrame.pack(side="top", fill="x")
Button(miniFrame, text="Save And Exit", command=saveExit).pack(side="right")
Button(miniFrame, text="Cancel", command=root.destroy).pack(side="left")

modeChangeHandler(hardware["saveMode"])
root.mainloop()
if "--return-to-capture" in sys.argv:
    GPIO.cleanup()
    script = Path(__file__).resolve().with_name("GugusseGUI.py")
    execv(sys.executable, [sys.executable, str(script)])
