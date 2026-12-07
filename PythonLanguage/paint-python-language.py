
import tkinter as tk
from tkinter import filedialog, colorchooser, messagebox
from PIL import Image, ImageDraw
import turtle
import threading
import queue
import math
import time
import sys

if hasattr(sys, "set_int_max_str_digits"):
    sys.set_int_max_str_digits(0)

ROOT_BG = "#171717"
PANEL_BG = "#242424"
PAINT_BG = "#8B4513"
TURTLE_BG = "#000000"

MAX_COLORS = 16
MAX_SPEED = 1_000_000
MAX_BATCH = 1000
MAX_FPS = 458349582345
VSYNC = False

root = tk.Tk()
root.title("Turtle Paint")
root.geometry("1200x850")
root.minsize(900, 650)
root.configure(bg=ROOT_BG)

paint_color = "#ffffff"
turtle_color = "#ffffff"
pen_size = 3
current_speed = MAX_SPEED
timed_duration_ns = None

drawing_job = False
draw_token = 0
image_queue = queue.Queue()

last_image_source = None
last_image_skip_background = False
resize_job = None
resize_redraw_token = 0

paint_tool = "kalem"
paint_current_item = None
paint_points = []
paint_start_pos = None
paint_preview = None


# ---------------- TURTLE ----------------

turtle_frame = tk.Frame(root, bg=TURTLE_BG)
turtle_frame.pack(fill="both", expand=True, padx=10, pady=(10, 5))

turtle_canvas = tk.Canvas(
    turtle_frame,
    bg=TURTLE_BG,
    width=1000,
    height=500,
    highlightthickness=0,
    borderwidth=0
)
turtle_canvas.pack(fill="both", expand=True)

screen = turtle.TurtleScreen(turtle_canvas)
screen.bgcolor(TURTLE_BG)
screen.tracer(0, 0)

pen = turtle.RawTurtle(screen)
pen.shape("classic")
pen.speed(0)
pen.pensize(pen_size)
pen.pencolor(turtle_color)


def update_screen():
    try:
        screen.update()
    except (tk.TclError, turtle.Terminator):
        pass


# ---------------- ALT ALAN ----------------

bottom = tk.Frame(root, bg=ROOT_BG)
bottom.pack(fill="both", expand=False, padx=10, pady=5)

paint_frame = tk.Frame(bottom, bg=PAINT_BG)
paint_frame.pack(side="left", fill="both", expand=True)

paint_canvas = tk.Canvas(
    paint_frame,
    bg=PAINT_BG,
    height=300,
    highlightthickness=0
)
paint_canvas.pack(fill="both", expand=True)


# ---------------- AYARLAR ----------------

settings = tk.Frame(bottom, bg=PANEL_BG, width=240)
settings.pack(side="right", fill="y", padx=(8, 0))
settings.pack_propagate(False)

settings_body = tk.Frame(settings, bg=PANEL_BG)
settings_body.pack(side="top", fill="both", expand=True)

settings_canvas = tk.Canvas(
    settings_body,
    bg=PANEL_BG,
    highlightthickness=0,
    width=220
)

settings_scrollbar = tk.Scrollbar(
    settings_body,
    orient="vertical",
    command=settings_canvas.yview,
    bg="#333333",
    troughcolor="#111111",
    activebackground="#555555"
)

settings_canvas.pack(side="left", fill="both", expand=True)
settings_scrollbar.pack(side="right", fill="y")


def move_settings_from_top_slider(value):
    first, last = settings_canvas.yview()
    max_position = max(
        0.0,
        1.0 - (float(last) - float(first))
    )
    settings_canvas.yview_moveto(float(value) * max_position)


def sync_settings_scrollbar(first, last):
    settings_scrollbar.set(first, last)

    max_position = max(
        0.000001,
        1.0 - (float(last) - float(first))
    )

    normalized = min(
        1.0,
        max(0.0, float(first) / max_position)
    )

    settings_top_slider.set(normalized)


settings_canvas.configure(yscrollcommand=sync_settings_scrollbar)

settings_content = tk.Frame(settings_canvas, bg=PANEL_BG)

settings_window = settings_canvas.create_window(
    (0, 0),
    window=settings_content,
    anchor="nw"
)


def update_scroll_region(event=None):
    settings_canvas.configure(
        scrollregion=settings_canvas.bbox("all")
    )


def update_content_width(event):
    settings_canvas.itemconfigure(
        settings_window,
        width=event.width
    )


settings_content.bind("<Configure>", update_scroll_region)
settings_canvas.bind("<Configure>", update_content_width)


def mousewheel_scroll(event):
    settings_canvas.yview_scroll(
        int(-event.delta / 120),
        "units"
    )


def linux_scroll_up(event):
    settings_canvas.yview_scroll(-1, "units")


def linux_scroll_down(event):
    settings_canvas.yview_scroll(1, "units")


def enable_mousewheel(event=None):
    settings_canvas.bind_all("<MouseWheel>", mousewheel_scroll)
    settings_canvas.bind_all("<Button-4>", linux_scroll_up)
    settings_canvas.bind_all("<Button-5>", linux_scroll_down)


def disable_mousewheel(event=None):
    settings_canvas.unbind_all("<MouseWheel>")
    settings_canvas.unbind_all("<Button-4>")
    settings_canvas.unbind_all("<Button-5>")


settings_canvas.bind("<Enter>", enable_mousewheel)
settings_canvas.bind("<Leave>", disable_mousewheel)
settings_content.bind("<Enter>", enable_mousewheel)
settings_content.bind("<Leave>", disable_mousewheel)


def make_button(text, command):
    return tk.Button(
        settings_content,
        text=text,
        command=command,
        bg="#111111",
        fg="white",
        activebackground="#333333",
        activeforeground="white",
        relief="flat",
        padx=5,
        pady=7,
        font=("Arial", 9, "bold")
    )


tk.Label(
    settings_content,
    text="TURTLE PAINT",
    bg=PANEL_BG,
    fg="white",
    font=("Arial", 13, "bold")
).pack(pady=8)


# ---------------- RENKLER ----------------

def choose_paint_color():
    global paint_color

    result = colorchooser.askcolor(color=paint_color)

    if result[1]:
        paint_color = result[1]


def choose_turtle_color():
    global turtle_color

    result = colorchooser.askcolor(color=turtle_color)

    if result[1]:
        turtle_color = result[1]
        pen.pencolor(turtle_color)


make_button("PAINT RENGİ", choose_paint_color).pack(
    fill="x", padx=8, pady=2
)

make_button("TURTLE RENGİ", choose_turtle_color).pack(
    fill="x", padx=8, pady=2
)


# ---------------- KALEM BOYUTU ----------------

tk.Label(
    settings_content,
    text="Kalem boyutu",
    bg=PANEL_BG,
    fg="white"
).pack(pady=(7, 0))


def set_pen_size(value):
    global pen_size

    pen_size = int(float(value))
    pen.pensize(pen_size)


size_slider = tk.Scale(
    settings_content,
    from_=1,
    to=20,
    orient="horizontal",
    bg=PANEL_BG,
    fg="white",
    highlightthickness=0,
    command=set_pen_size
)

size_slider.set(3)
size_slider.pack(fill="x", padx=8)


# ---------------- PAINT ARAÇLARI ----------------

tk.Label(
    settings_content,
    text="PAINT ARAÇLARI",
    bg=PANEL_BG,
    fg="white",
    font=("Arial", 10, "bold")
).pack(pady=(12, 4))


def set_paint_tool(tool):
    global paint_tool
    global paint_current_item
    global paint_points
    global paint_start_pos
    global paint_preview

    paint_tool = tool
    paint_current_item = None
    paint_points = []
    paint_start_pos = None

    if paint_preview is not None:
        paint_canvas.delete(paint_preview)
        paint_preview = None

    tool_status.config(text="Seçili araç: " + tool.upper())


tool_status = tk.Label(
    settings_content,
    text="Seçili araç: KALEM",
    bg=PANEL_BG,
    fg="#55dd77"
)
tool_status.pack(pady=3)

make_button(
    "KALEM",
    lambda: set_paint_tool("kalem")
).pack(fill="x", padx=8, pady=2)

make_button(
    "DAİRE",
    lambda: set_paint_tool("daire")
).pack(fill="x", padx=8, pady=2)

make_button(
    "SİLGİ",
    lambda: set_paint_tool("silgi")
).pack(fill="x", padx=8, pady=2)


# ---------------- HIZ ----------------

tk.Label(
    settings_content,
    text="Çizim hızı",
    bg=PANEL_BG,
    fg="white"
).pack(pady=(8, 2))

speed_entry = tk.Entry(
    settings_content,
    bg="#111111",
    fg="white",
    insertbackground="white",
    relief="flat",
    justify="center"
)

speed_entry.insert(0, str(current_speed))
speed_entry.pack(fill="x", padx=8, pady=3)


def update_speed_from_entry(event=None):
    global current_speed

    try:
        value = int(speed_entry.get())
        current_speed = max(1, min(MAX_SPEED, value))

        speed_entry.delete(0, tk.END)
        speed_entry.insert(0, str(current_speed))

        speed_slider.set(math.log10(current_speed))

    except ValueError:
        messagebox.showerror(
            "Hata",
            "1 ile 1.000.000 arasında sayı gir."
        )


def update_speed_from_slider(value):
    global current_speed

    current_speed = max(
        1,
        min(MAX_SPEED, round(10 ** float(value)))
    )

    speed_entry.delete(0, tk.END)
    speed_entry.insert(0, str(current_speed))


speed_slider = tk.Scale(
    settings_content,
    from_=0,
    to=6,
    resolution=0.01,
    orient="horizontal",
    bg=PANEL_BG,
    fg="white",
    highlightthickness=0,
    command=update_speed_from_slider
)

speed_slider.set(6)
speed_slider.pack(fill="x", padx=8)

speed_entry.bind("<Return>", update_speed_from_entry)
speed_entry.bind("<FocusOut>", update_speed_from_entry)

tk.Label(
    settings_content,
    text="1 - 1.000.000",
    bg=PANEL_BG,
    fg="#aaaaaa"
).pack()


# ---------------- FPS ----------------

tk.Label(
    settings_content,
    text="EKRAN AYARLARI",
    bg=PANEL_BG,
    fg="white",
    font=("Arial", 10, "bold")
).pack(pady=(12, 4))

tk.Label(
    settings_content,
    text="VSync: OFF",
    bg=PANEL_BG,
    fg="#55dd77"
).pack()

tk.Label(
    settings_content,
    text=f"Max FPS hedefi:\n{MAX_FPS}",
    bg=PANEL_BG,
    fg="white",
    wraplength=190
).pack(pady=4)

tk.Label(
    settings_content,
    text="Gerçek FPS donanım ve Tkinter tarafından belirlenir.",
    bg=PANEL_BG,
    fg="#aaaaaa",
    wraplength=190,
    font=("Arial", 8)
).pack(padx=5)


# ---------------- PAINT ----------------

def get_paint_color():
    if paint_tool == "silgi":
        return PAINT_BG
    return paint_color


def paint_start(event):
    global paint_current_item
    global paint_points
    global paint_start_pos
    global paint_preview

    x, y = event.x, event.y

    if paint_tool in ("kalem", "silgi"):
        paint_points = [x, y]

        paint_current_item = paint_canvas.create_line(
            x, y, x, y,
            fill=get_paint_color(),
            width=pen_size * (3 if paint_tool == "silgi" else 1),
            capstyle=tk.ROUND,
            joinstyle=tk.ROUND,
            smooth=True,
            splinesteps=36
        )

    elif paint_tool == "daire":
        paint_start_pos = (x, y)

        paint_preview = paint_canvas.create_oval(
            x, y, x, y,
            outline=paint_color,
            width=pen_size,
            tags=("preview",)
        )


def paint_move(event):
    global paint_points
    global paint_preview

    x, y = event.x, event.y

    if paint_tool in ("kalem", "silgi"):
        if paint_current_item is None:
            return

        paint_points.extend([x, y])

        paint_canvas.coords(
            paint_current_item,
            *paint_points
        )

    elif paint_tool == "daire":
        if paint_start_pos is None:
            return

        if paint_preview is not None:
            paint_canvas.delete(paint_preview)

        x1, y1 = paint_start_pos

        dx = x - x1
        dy = y - y1
        radius = max(abs(dx), abs(dy))

        x2 = x1 + (radius if dx >= 0 else -radius)
        y2 = y1 + (radius if dy >= 0 else -radius)

        paint_preview = paint_canvas.create_oval(
            x1, y1, x2, y2,
            outline=paint_color,
            width=pen_size,
            tags=("preview",)
        )


def paint_stop(event):
    global paint_current_item
    global paint_points
    global paint_start_pos
    global paint_preview

    if paint_tool == "daire" and paint_start_pos is not None:
        if paint_preview is not None:
            paint_canvas.delete(paint_preview)

        x1, y1 = paint_start_pos
        x, y = event.x, event.y

        dx = x - x1
        dy = y - y1
        radius = max(abs(dx), abs(dy))

        x2 = x1 + (radius if dx >= 0 else -radius)
        y2 = y1 + (radius if dy >= 0 else -radius)

        paint_canvas.create_oval(
            x1, y1, x2, y2,
            outline=paint_color,
            width=pen_size
        )

    paint_current_item = None
    paint_points = []
    paint_start_pos = None
    paint_preview = None


paint_canvas.bind("<Button-1>", paint_start)
paint_canvas.bind("<B1-Motion>", paint_move)
paint_canvas.bind("<ButtonRelease-1>", paint_stop)


def clear_paint():
    global paint_current_item
    global paint_points
    global paint_start_pos
    global paint_preview

    paint_canvas.delete("all")
    paint_current_item = None
    paint_points = []
    paint_start_pos = None
    paint_preview = None


# ---------------- ÇİZİM KONTROLÜ ----------------

def cancel_drawing():
    global draw_token
    global drawing_job

    draw_token += 1
    drawing_job = False


def clear_turtle():
    global last_image_source

    cancel_drawing()
    last_image_source = None

    pen.clear()
    pen.penup()
    pen.home()
    pen.pencolor(turtle_color)
    pen.pendown()

    update_screen()


def get_batch_settings():
    batch = max(1, min(MAX_BATCH, current_speed))
    target_segments_per_second = 10 * current_speed

    delay = max(
        1,
        int(1000 * batch / target_segments_per_second)
    )

    return batch, delay


def draw_segments(segments, token, index=0):
    global drawing_job

    if token != draw_token:
        return

    total_segments = len(segments)

    if index >= total_segments:
        drawing_job = False
        pen.penup()
        pen.pencolor(turtle_color)
        pen.pendown()
        update_screen()
        return

    if timed_duration_ns is not None and total_segments > 0:
        duration_ms = timed_duration_ns // 1_000_000

        if duration_ms <= 0:
            batch = MAX_BATCH
            delay = 1
        else:
            target_callbacks = max(1, (duration_ms + 49) // 50)

            required_batch = max(
                1,
                (total_segments + target_callbacks - 1) // target_callbacks
            )

            batch = min(MAX_BATCH, required_batch)

            callback_count = (
                total_segments + batch - 1
            ) // batch

            delay = max(1, duration_ms // callback_count)

    else:
        batch, delay = get_batch_settings()

    end = min(total_segments, index + batch)

    for x1, y1, x2, y2, color in segments[index:end]:
        pen.pencolor(color)
        pen.penup()
        pen.goto(x1, y1)
        pen.pendown()
        pen.goto(x2, y2)

    update_screen()

    if end < total_segments:
        schedule_after_unlimited(
            delay,
            lambda: draw_segments(segments, token, end)
        )
    else:
        drawing_job = False
        pen.penup()
        pen.pencolor(turtle_color)
        pen.pendown()
        update_screen()


def check_image_queue():
    global drawing_job

    try:
        while True:
            token, result = image_queue.get_nowait()

            if token != draw_token:
                continue

            if isinstance(result, Exception):
                drawing_job = False
                messagebox.showerror("Resim hatası", str(result))
                return

            draw_segments(result, token)
            return

    except queue.Empty:
        pass

    if drawing_job:
        root.after(50, check_image_queue)


# ---------------- RESİM İŞLEME ----------------

def prepare_image_worker(
    image,
    skip_background,
    token,
    canvas_width,
    canvas_height
):
    try:
        image = image.convert("RGBA")

        if image.width <= 0 or image.height <= 0:
            raise ValueError("Geçersiz resim.")

        image = image.resize(
            (canvas_width, canvas_height),
            Image.Resampling.LANCZOS
        )

        nw = canvas_width
        nh = canvas_height

        background = Image.new(
            "RGBA",
            image.size,
            (0, 0, 0, 255)
        )

        background.alpha_composite(image)
        rgb = background.convert("RGB")

        mask = Image.new("L", rgb.size, 255)

        if skip_background:
            px = rgb.load()
            mp = mask.load()

            br = int(PAINT_BG[1:3], 16)
            bg = int(PAINT_BG[3:5], 16)
            bb = int(PAINT_BG[5:7], 16)

            for y in range(nh):
                for x in range(nw):
                    r, g, b = px[x, y]

                    if (
                        abs(r - br) < 12
                        and abs(g - bg) < 12
                        and abs(b - bb) < 12
                    ):
                        mp[x, y] = 0

        quantized = rgb.quantize(
            colors=MAX_COLORS,
            method=Image.Quantize.MEDIANCUT
        ).convert("RGB")

        px = quantized.load()
        mp = mask.load()

        offset_x = -nw / 2
        offset_y = nh / 2

        segments = []

        for y in range(nh):
            x = 0

            while x < nw:
                if mp[x, y] == 0:
                    x += 1
                    continue

                color = px[x, y]
                start = x
                x += 1

                while (
                    x < nw
                    and px[x, y] == color
                    and mp[x, y] != 0
                ):
                    x += 1

                color_hex = "#{:02x}{:02x}{:02x}".format(*color)

                segments.append((
                    offset_x + start,
                    offset_y - y,
                    offset_x + x,
                    offset_y - y,
                    color_hex
                ))

        image_queue.put((token, segments))

    except Exception as error:
        image_queue.put((token, error))


def start_turtle_image(image, skip_background=False, save_source=True):
    global drawing_job
    global last_image_source
    global last_image_skip_background

    cancel_drawing()

    if save_source:
        last_image_source = image.copy()
        last_image_skip_background = skip_background

    token = draw_token
    drawing_job = True

    root.update_idletasks()

    cw = max(100, turtle_canvas.winfo_width())
    ch = max(100, turtle_canvas.winfo_height())

    threading.Thread(
        target=prepare_image_worker,
        args=(image.copy(), skip_background, token, cw, ch),
        daemon=True
    ).start()

    root.after(50, check_image_queue)


def open_image():
    path = filedialog.askopenfilename(
        filetypes=[
            ("Resimler", "*.png *.jpg *.jpeg *.bmp *.webp")
        ]
    )

    if not path:
        return

    try:
        with Image.open(path) as img:
            start_turtle_image(img.copy(), False)

    except Exception as error:
        messagebox.showerror("Dosya hatası", str(error))


# ---------------- PAINT TURTLE AKTARIMI ----------------

def send_paint_to_turtle():
    try:
        width = max(1, paint_canvas.winfo_width())
        height = max(1, paint_canvas.winfo_height())

        image = Image.new(
            "RGB",
            (width, height),
            PAINT_BG
        )

        draw = ImageDraw.Draw(image)

        for item in paint_canvas.find_all():
            if "preview" in paint_canvas.gettags(item):
                continue

            item_type = paint_canvas.type(item)
            coords = paint_canvas.coords(item)

            if item_type == "line":
                color = paint_canvas.itemcget(item, "fill")

                width_value = max(
                    1,
                    int(float(paint_canvas.itemcget(item, "width")))
                )

                if len(coords) >= 4:
                    draw.line(
                        coords,
                        fill=color,
                        width=width_value,
                        joint="curve"
                    )

            elif item_type == "oval":
                outline = paint_canvas.itemcget(item, "outline")

                width_value = max(
                    1,
                    int(float(paint_canvas.itemcget(item, "width")))
                )

                draw.ellipse(
                    coords,
                    outline=outline,
                    width=width_value
                )

        start_turtle_image(image, True)

    except Exception as error:
        messagebox.showerror("Paint hatası", str(error))


# ---------------- BOYUT DEĞİŞİMİ ----------------

def on_turtle_canvas_resize(event=None):
    global resize_job
    global resize_redraw_token

    if event is not None:
        if event.width < 100 or event.height < 100:
            return

    resize_redraw_token += 1
    my_token = resize_redraw_token

    if resize_job is not None:
        root.after_cancel(resize_job)

    def redraw():
        global resize_job

        resize_job = None

        if my_token != resize_redraw_token:
            return

        try:
            root.update_idletasks()
            screen._resize()

            if last_image_source is not None:
                start_turtle_image(
                    last_image_source,
                    last_image_skip_background,
                    save_source=False
                )
            else:
                update_screen()

        except (tk.TclError, turtle.Terminator):
            pass

    resize_job = root.after(500, redraw)


turtle_canvas.bind("<Configure>", on_turtle_canvas_resize)


# ---------------- SÜRELİ ÇİZİM ----------------

TIME_UNITS_NS = {
    "nanosaniye": 1,
    "milisaniye": 1_000_000,
    "saniye": 1_000_000_000,
    "dakika": 60 * 1_000_000_000,
    "saat": 60 * 60 * 1_000_000_000,
    "gün": 24 * 60 * 60 * 1_000_000_000,
    "yıl": 31_556_952 * 1_000_000_000,
    "asır": 100 * 31_556_952 * 1_000_000_000,
}

MAX_TK_AFTER_MS = 2_000_000_000

timed_draw_var = tk.BooleanVar(value=False)


def schedule_after_unlimited(delay_ms, callback):
    delay_ms = max(0, int(delay_ms))

    if delay_ms > MAX_TK_AFTER_MS:
        root.after(
            MAX_TK_AFTER_MS,
            lambda remaining=delay_ms - MAX_TK_AFTER_MS: schedule_after_unlimited(
                remaining, callback
            )
        )
    else:
        root.after(delay_ms, callback)


def configure_timed_drawing():
    global timed_duration_ns

    dialog = tk.Toplevel(root)
    dialog.title("Süreli çizim süresi")
    dialog.configure(bg=PANEL_BG)
    dialog.resizable(False, False)
    dialog.transient(root)
    dialog.grab_set()

    tk.Label(
        dialog,
        text="Çizim ne kadar sürede tamamlansın?",
        bg=PANEL_BG,
        fg="white",
        font=("Arial", 10, "bold")
    ).pack(padx=16, pady=(14, 8))

    row = tk.Frame(dialog, bg=PANEL_BG)
    row.pack(padx=16, pady=5)

    amount_entry = tk.Entry(
        row,
        width=22,
        bg="#111111",
        fg="white",
        insertbackground="white",
        relief="flat",
        justify="center"
    )
    amount_entry.insert(0, "1")
    amount_entry.pack(side="left", ipady=5, padx=(0, 8))

    unit_var = tk.StringVar(value="gün")

    unit_menu = tk.OptionMenu(
        row,
        unit_var,
        *TIME_UNITS_NS.keys()
    )

    unit_menu.configure(
        bg="#111111",
        fg="white",
        activebackground="#333333",
        activeforeground="white",
        highlightthickness=0
    )

    unit_menu["menu"].configure(
        bg="#111111",
        fg="white"
    )

    unit_menu.pack(side="left")

    def save_duration():
        global timed_duration_ns

        raw = amount_entry.get().strip().replace("_", "")

        try:
            amount = int(raw)

            if amount <= 0:
                raise ValueError

            timed_duration_ns = amount * TIME_UNITS_NS[unit_var.get()]

        except ValueError:
            messagebox.showerror(
                "Geçersiz süre",
                "Sıfırdan büyük, tam sayı bir süre gir.",
                parent=dialog
            )
            return

        timed_draw_var.set(True)

        timed_status.config(
            text=f"Hedef: {amount} {unit_var.get()}",
            fg="#55dd77"
        )

        dialog.destroy()

    buttons = tk.Frame(dialog, bg=PANEL_BG)
    buttons.pack(fill="x", padx=16, pady=(8, 14))

    tk.Button(
        buttons,
        text="KAYDET",
        command=save_duration,
        bg="#111111",
        fg="white",
        relief="flat",
        padx=12,
        pady=5
    ).pack(side="left", expand=True, fill="x", padx=(0, 4))

    tk.Button(
        buttons,
        text="İPTAL",
        command=dialog.destroy,
        bg="#111111",
        fg="white",
        relief="flat",
        padx=12,
        pady=5
    ).pack(side="left", expand=True, fill="x", padx=(4, 0))

    amount_entry.focus_set()
    amount_entry.selection_range(0, tk.END)
    dialog.bind("<Return>", lambda event: save_duration())


def disable_timed_drawing():
    global timed_duration_ns

    timed_duration_ns = None
    timed_draw_var.set(False)

    timed_status.config(
        text="Süreli çizim: Kapalı",
        fg="#aaaaaa"
    )


timed_draw_checkbox = tk.Checkbutton(
    settings_content,
    text="SÜRELİ ÇİZİM",
    variable=timed_draw_var,
    command=lambda: (
        configure_timed_drawing()
        if timed_draw_var.get()
        else disable_timed_drawing()
    ),
    bg=PANEL_BG,
    fg="white",
    selectcolor="#111111",
    activebackground=PANEL_BG,
    activeforeground="white",
    font=("Arial", 9, "bold")
)

timed_draw_checkbox.pack(
    fill="x",
    padx=8,
    pady=(12, 2)
)

timed_status = tk.Label(
    settings_content,
    text="Süreli çizim: Kapalı",
    bg=PANEL_BG,
    fg="#aaaaaa",
    font=("Arial", 8)
)

timed_status.pack(
    anchor="w",
    padx=10,
    pady=(0, 4)
)

make_button(
    "SÜRELİ ÇİZİMİ AYARLA",
    configure_timed_drawing
).pack(fill="x", padx=8, pady=2)

make_button(
    "SÜRELİ ÇİZİMİ KAPAT",
    disable_timed_drawing
).pack(fill="x", padx=8, pady=2)

settings_top_slider = tk.Scale(
    settings_content,
    from_=0,
    to=1,
    resolution=0.001,
    orient="horizontal",
    showvalue=False,
    sliderlength=28,
    width=9,
    bg=PANEL_BG,
    fg="white",
    troughcolor="#111111",
    activebackground="#777777",
    highlightthickness=0,
    bd=0,
    command=move_settings_from_top_slider
)

settings_top_slider.pack(
    fill="x",
    padx=8,
    pady=(5, 2)
)


# ---------------- BUTONLAR ----------------

make_button("PNG AÇ", open_image).pack(
    fill="x",
    padx=8,
    pady=3
)

make_button("TURTLE'A GÖNDER", send_paint_to_turtle).pack(
    fill="x",
    padx=8,
    pady=3
)

make_button("ÇİZİMİ DURDUR", cancel_drawing).pack(
    fill="x",
    padx=8,
    pady=3
)

make_button("TURTLE TEMİZLE", clear_turtle).pack(
    fill="x",
    padx=8,
    pady=3
)

make_button("PAINT TEMİZLE", clear_paint).pack(
    fill="x",
    padx=8,
    pady=3
)


# ---------------- KLAVYE ----------------

def move_up():
    pen.setheading(90)
    pen.forward(20)
    update_screen()


def move_down():
    pen.setheading(270)
    pen.forward(20)
    update_screen()


def move_left():
    pen.setheading(180)
    pen.forward(20)
    update_screen()


def move_right():
    pen.setheading(0)
    pen.forward(20)
    update_screen()


def toggle_pen():
    if pen.isdown():
        pen.penup()
    else:
        pen.pendown()


def toggle_fullscreen():
    root.attributes(
        "-fullscreen",
        not root.attributes("-fullscreen")
    )


def key_handler(event):
    key = event.keysym.lower()

    if key == "up":
        move_up()
    elif key == "down":
        move_down()
    elif key == "left":
        move_left()
    elif key == "right":
        move_right()
    elif key == "space":
        toggle_pen()
    elif key == "c":
        clear_turtle()
    elif key == "f11":
        toggle_fullscreen()
    elif key == "escape":
        root.attributes("-fullscreen", False)


root.bind_all("<Key>", key_handler)


# ---------------- KAPANIŞ ----------------

def on_close():
    cancel_drawing()
    root.destroy()


root.protocol("WM_DELETE_WINDOW", on_close)
root.after(500, root.focus_force)
root.mainloop()
