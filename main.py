# python
#
# This file is part of the qtFractals distribution
# (https://github.com/OdysseusLSe/qtFractals).
# Copyright (c) 2026 Lavrentios Servissoglou.
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the Apache 2.0 license as published.
#
# This program is distributed in the hope that it will be useful, but
# WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.
#
# You should have received a copy of the Apache 2.0 license
# along with this program.
# If not, see <http://www.apache.org/licenses/LICENSE-2.0>.
#

import argparse
import math
import platform
import pprint
import re
import sys

import logging as pylog
import numpy as np
np.set_printoptions(precision=16)

from osarch import detect_system_architecture
from platformdirs import user_log_path

from PySide6 import QtWidgets
from PySide6.QtCore import QEvent, QFile, Qt, QTextStream, QTimer, QUrl
from PySide6.QtGui import (
    QAction,
    QBrush,
    QColor,
    QFont,
    QFontDatabase,
    QIcon,
    QKeySequence,
    QPixmap
)
from PySide6.QtMultimedia import QSoundEffect
from PySide6.QtWidgets import (
    QApplication,
    QLabel,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QSplashScreen,
    QToolButton,
    QWidget
)

from MainWindow_ui import Ui_MainWindow

from MiscHelpers import Percent
from PlotWindow import PlotWindow
from Logging import Logging
from ReadmeDialog import ReadmeDialog

import resources_rc

APP_NAME    = "qtCalc"
APP_VERSION = "v20270101.2"
APP_L_ICON  = ""
APP_M_ICON  = ":/ui/icon.icns"
APP_W_ICON  = ":/ui/icon.ico"
OS_NAME     = platform.system()


#
# -----------------------------------------------
#

def make_font(size_delta: int = 0, weight: QFont.Weight = QFont.Weight.Normal) -> QFont:
    font = QFont(QApplication.font())
    font.setPointSize(font.pointSize() + size_delta)
    font.setWeight(weight)
    return font


#
# -----------------------------------------------
#

class PersistentSplash(QSplashScreen):
    def __init__(self, pixmap: QPixmap):
        super().__init__(
            pixmap,
            Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint,
        )
        self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow, True)

    def mousePressEvent(self, event):
        event.ignore()


#
# -----------------------------------------------
#

class MainWindow(QMainWindow, Ui_MainWindow):

    def __init__(self, path_2_icon, expression=""):
        super().__init__()
        self.setupUi(self)
        self.log = Logging("MainWindow")

        self.setWindowTitle(APP_NAME)

        self.log.write(f"--- {APP_NAME} {APP_VERSION} ---")
        self.log.entry(f"__init__('{path_2_icon}','{expression}')")

        # Defaults for color scheme / theme / ...
        self.theme_userdefined = False
        hints = app.styleHints()
        hints.colorSchemeChanged.connect(self.theme_changed_by_os)
        self.toggle_theme(True)

        self.status_lbl = QLabel("Ready")
        self.status_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_bar.addWidget(self.status_lbl, 1)
        QApplication.instance().installEventFilter(self)

        try:
            self.setWindowIcon(QIcon(path_2_icon))
        except Exception:
            self.status_lbl.setText("Cannot load window icon!")
            self.log.warning("Cannot load window icon!")

        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        self.define_actions()

        # Preload sounds for button clicks and pressed keys
        self.preload_sounds()

        all_buttons = self.findChildren(QPushButton)
        for button in all_buttons:
            if button != self.btn_RAD and button != self.btn_DEG:
                button.clicked.connect(self.on_button_clicked)
                button.clicked.connect(self.btn_key_sound.play)

        self.advanced_operator()
        self.button_mapping()

        self.set_font_for_widgets()

        self.history_list.model().rowsInserted.connect(
            self.history_list.scrollToBottom
        )
        self.history_list.itemDoubleClicked.connect(self.on_item_double_clicked)

        self.history_item = 0
        self.memory_index = -1
        self.tokens       = []
        self.is_2nd       = False
        self.result       = None

        self.RAD = True
        self.btn_RAD.setStyleSheet("""
            background-color: lightgrey;
            color: green;
            border: 1 solid;
            padding: 3;
        """)
        self.btn_RAD.clicked.connect(self.toggle_deg_rad)

        self.DEG = False
        self.btn_DEG.setStyleSheet("""
            background-color: lightgrey;
            color: salmon;
            border: 1 solid;
            padding: 3;
        """)
        self.btn_DEG.clicked.connect(self.toggle_deg_rad)

        self.expression_line.setStyleSheet("""
            background-color: darkgreen;
            color: lightgreen;
            border: 3px solid;
        """)

        # For 2D plots (see method 'plot_expression')
        self.curve = False
        self.is_2d_visible = False

        # For 3D plots (see method 'plot_expression')
        self.surface = False
        self.is_3d_visible = False

        if expression:
            self.expression_line.setText(expression)
            if "x" in expression:
                self.log.write("At least one unknown variable --> 2D/3D-plot")
                self.plot_expression()
            else:
                self.log.write("Trigger evaluation of expression.")
                self.evaluate_expression(expression)

        self.expression_line.setFocus()

        self.log.exit("__init__")

    #
    # -----------------------------------------------
    # Advanced Operator Methods
    # -----------------------------------------------
    #

    def advanced_operator(self):
        self.log.entry("advanced_operator()")

        # Operators with their precedence and associativity
        self.infix_operators = {
            '+'  : (1, True),
            '-'  : (1, True),
            '*'  : (2, True),
            '/'  : (2, True),
            '^'  : (3, False)
        }

        self.postfix_operators = {'%', '!', 'b', 'h'}

        # Functions with their corresponding implementations and # of arguments
        self.functions = {
            'abs'   : (math.fabs, 1),
            'acos'  : (math.acos, 1),
            'acosh' : (math.acosh, 1),
            'AND'   : (self.bitwise_and, 2),
            'asin'  : (math.asin, 1),
            'asinh' : (math.asinh, 1),
            'atan'  : (math.atan, 1),
            'atanh' : (math.atanh, 1),
            'bin'   : (self.dec_2_bin, 1),
            'cos'   : (math.cos, 1),
            'cosh'  : (math.cosh, 1),
            'erf'   : (math.erf, 1),
            'exp'   : (math.exp, 1),
            'gamma' : (math.gamma, 1),
            'lg2'   : (math.log2, 1),
            'ln'    : (math.log, 1),
            'log'   : (math.log10, 1),
            'LShift': (self.bitwise_lshift, 2),
            'max'   : (math.fmax, 2),
            'min'   : (math.fmin, 2),
            'mod'   : (math.fmod, 2),
            'NOT'   : (self.bitwise_not, 1),
            'OR'    : (self.bitwise_or, 2),
            'RShift': (self.bitwise_rshift, 2),
            'sin'   : (math.sin, 1),
            'sinh'  : (math.sinh, 1),
            'sqrt'  : (math.sqrt, 1),
            'sqrt3' : (math.cbrt, 1),
            'tan'   : (math.tan, 1),
            'tanh'  : (math.tanh, 1),
            'XOR'   : (self.bitwise_xor, 2),
            'YrootX': (self.yth_root_of_x, 2)
        }

        self.trig_functions = [
            'acos',
            'acosh',
            'asin',
            'asinh',
            'atan',
            'atanh',
            'cos',
            'cosh',
            'sin',
            'sinh',
            'tan',
            'tanh'
        ]

        self.powers         = ['^2', '^3']

        # Predefined constants
        self.variables = {
            'pi' : math.pi,
            'e'  : math.e,
            'x'  : 'x',
            'y'  : 'y',
        }

        self.log.exit("advanced_operator")

    #
    # -----------------------------------------------
    # Bitwise AND
    # -----------------------------------------------
    #

    def bitwise_and(self, a, b):
        self.log.entry(f"bitwise_and({a},{b})")

        a_fractional, a_integer = math.modf(a)
        b_fractional, b_integer = math.modf(b)

        if a_fractional == 0.0 and b_fractional == 0.0:
            self.log.exit("bitwise_and")
            return (int(a_integer) & int(b_integer))

        self.log.exit("bitwise_and")
        self.error_sound.play()
        raise ValueError("Bitwise AND requires integers, got float(s)!")

    #
    # -----------------------------------------------
    # Bitwise Left Shift
    # -----------------------------------------------
    #

    def bitwise_lshift(self, a, b):
        self.log.entry(f"bitwise_lshift({a},{b})")

        a_fractional, a_integer = math.modf(a)
        b_fractional, b_integer = math.modf(b)

        if a_fractional != 0.0 or b_fractional != 0.0:
            self.error_sound.play()
            self.log.exit("bitwise_lshift")
            raise ValueError("Bitwise '<<' requires integers, got float(s)!")

        if b_integer <= 0.0:
            self.error_sound.play()
            self.log.exit("bitwise_lshift")
            raise_str = "Bitwise '<<' requires positive value as 2nd argument!"
            raise ValueError(raise_str)

        self.log.exit("bitwise_lshift")
        return (int(a_integer)<< int(b_integer))

    #
    # -----------------------------------------------
    # Bitwise NOT
    # -----------------------------------------------
    #

    def bitwise_not(self, a):
        self.log.entry(f"bitwise_not({a})")

        fractional, integer = math.modf(a)

        if fractional == 0.0:
            self.log.exit("bitwise_not")
            return (~int(integer))

        self.log.exit("bitwise_not")
        self.error_sound.play()
        raise ValueError("Bitwise NOT requires an integer, got a float!")

    #
    # -----------------------------------------------
    # Bitwise OR
    # -----------------------------------------------
    #

    def bitwise_or(self, a, b):
        self.log.entry(f"bitwise_or({a},{b})")

        a_fractional, a_integer = math.modf(a)
        b_fractional, b_integer = math.modf(b)

        if a_fractional == 0.0 and b_fractional == 0.0:
            self.log.exit("bitwise_or")
            return (int(a_integer) | int(b_integer))

        self.log.exit("bitwise_or")
        self.error_sound.play()
        raise ValueError("Bitwise OR requires integers, got float(s)!")

    #
    # -----------------------------------------------
    # Bitwise Right Shift
    # -----------------------------------------------
    #

    def bitwise_rshift(self, a, b):
        self.log.entry(f"bitwise_rshift({a},{b})")

        a_fractional, a_integer = math.modf(a)
        b_fractional, b_integer = math.modf(b)

        if a_fractional != 0.0 or b_fractional != 0.0:
            self.error_sound.play()
            self.log.exit("bitwise_rshift")
            raise ValueError("Bitwise '>>' requires integers, got float(s)!")

        if b_integer <= 0.0:
            self.error_sound.play()
            self.log.exit("bitwise_rshift")
            raise_str = "Bitwise '>>' requires positive value as 2nd argument!"
            raise ValueError(raise_str)

        self.log.exit("bitwise_rshift")
        return (int(a_integer) >> int(b_integer))

    #
    # -----------------------------------------------
    # Bitwise XOR
    # -----------------------------------------------
    #

    def bitwise_xor(self, a, b):
        self.log.entry(f"bitwise_xor({a},{b})")

        a_fractional, a_integer = math.modf(a)
        b_fractional, b_integer = math.modf(b)

        if a_fractional == 0.0 and b_fractional == 0.0:
            self.log.exit("bitwise_or")
            return (int(a_integer) ^ int(b_integer))

        self.log.exit("bitwise_xor")
        self.error_sound.play()
        raise ValueError("Bitwise XOR requires integers, got float(s)!")

    #
    # -----------------------------------------------
    # Map buttons to their corresponding expressions
    # -----------------------------------------------
    #

    def button_mapping(self):
        self.log.entry("button_mapping()")

        self.buttons = {
            "btn_0"             : "0",
            "btn_1"             : "1",
            "btn_2"             : "2",
            "btn_3"             : "3",
            "btn_4"             : "4",
            "btn_5"             : "5",
            "btn_6"             : "6",
            "btn_7"             : "7",
            "btn_8"             : "8",
            "btn_9"             : "9",
            "btn_10powerX"      : "10^(",
            "btn_abs"           : "abs(",
            "btn_acos"          : "acos(",
            "btn_acosh"         : "acosh(",
            "btn_AND"           : "AND(",
            "btn_asin"          : "asin(",
            "btn_asinh"         : "asinh(",
            "btn_atan"          : "atan(",
            "btn_atanh"         : "atanh(",
            "btn_bin"           : "bin(",
            "btn_bracket_left"  : "(",
            "btn_bracket_right" : ")",
            "btn_cbrt"          : "sqrt3(",
            "btn_clear"         : "C",
            "btn_comma"         : ",",
            "btn_cos"           : "cos(",
            "btn_cosh"          : "cosh(",
            "btn_cube"          : "^3",
            "btn_divide"        : "/",
            "btn_dot"           : ".",
            "btn_e"             : "e",
            "btn_equal"         : "=",
            "btn_erf"           : "erf(",
            "btn_fac"           : "!",
            "btn_gamma"         : "gamma(",
            "btn_hex"           : "hex(",
            "btn_is_bin"        : "b",
            "btn_lg2"           : "lg2(",
            "btn_ln"            : "ln(",
            "btn_log"           : "log(",
            "btn_LShift"        : "LShift(",
            "btn_max"           : "max(",
            "btn_min"           : "min(",
            "btn_minus"         : "-",
            "btn_mod"           : "mod(",
            "btn_multiply"      : "*",
            "btn_NOT"           : "NOT(",
            "btn_OR"            : "OR(",
            "btn_percent"       : "%",
            "btn_pi"            : "pi",
            "btn_plus"          : "+",
            "btn_RShift"        : "RShift(",
            "btn_unary_minus"   : "-",
            "btn_sin"           : "sin(",
            "btn_sinh"          : "sinh(",
            "btn_sqrt"          : "sqrt(",
            "btn_square"        : "^2",
            "btn_tan"           : "tan(",
            "btn_tanh"          : "tanh(",
            "btn_unary_minus"   : "-",
            "btn_x"             : "x",
            "btn_XOR"           : "XOR(",
            "btn_XpowerY"       : "^",
            "btn_y"             : "y",
            "btn_YrootX"        : "YrootX("
        }

        self.log.exit("button_mapping()")

    #
    # -----------------------------------------------
    # Convert decimal to binary
    # -----------------------------------------------
    #

    def dec_2_bin(self, value):
        self.log.entry(f"dec_2_bin({value})")

        int_value = int(value)
        raw_binary_string = str(bin(int_value))
        pos = raw_binary_string.lower().find("b") + 1
        binary_string = raw_binary_string[pos:] + "b"

        self.log.exit("dec_2_bin")
        return binary_string

    #
    # -----------------------------------------------
    # Define toolbar actions
    # -----------------------------------------------
    #

    def define_actions(self):
        self.log.entry("define_actions()")

        self.status_lbl.setText("Build toolbar")

        self.toolbar.setFloatable(False)
        self.toolbar.setMovable(False)

        toggle_2d_window_action = QAction("2D", self)
        toggle_2d_window_action.setShortcut(QKeySequence("Ctrl+Shift+2"))
        toggle_2d_window_action.setToolTip("Show/Hide 2D window")
        toggle_2d_window_action.setStatusTip("Show/Hide 2D window")
        toggle_2d_window_action.triggered.connect(self.toggle_2d_window)
        self.toolbar.addAction(toggle_2d_window_action)

        self.toolbar.addSeparator()

        toggle_3d_window_action = QAction("3D", self)
        toggle_3d_window_action.setShortcut(QKeySequence("Ctrl+Shift+3"))
        toggle_3d_window_action.setToolTip("Show/Hide 3D window")
        toggle_3d_window_action.setStatusTip("Show/Hide 3D window")
        toggle_3d_window_action.triggered.connect(self.toggle_3d_window)
        self.toolbar.addAction(toggle_3d_window_action)

        self.toolbar.addSeparator()

        self.sound_on_code  = "\U0001F508"
        self.sound_off_code = "\U0001F507"
        self.toggle_sound_action = QAction(self.sound_on_code, self)
        self.toggle_sound_action.setShortcut(QKeySequence("Ctrl+Shift+S"))
        self.toggle_sound_action.setToolTip("Toggle sound")
        self.toggle_sound_action.setStatusTip("Toggle sound")
        self.toggle_sound_action.triggered.connect(self.toggle_sound_on_off)
        self.toolbar.addAction(self.toggle_sound_action)

        self.toolbar.addSeparator()

        self.tt_action = QAction("🌗", self)
        self.tt_action.setShortcut(QKeySequence("Ctrl+Shift+T"))
        self.tt_action.setToolTip("Toggle theme")
        self.tt_action.setStatusTip("Toggle theme")
        self.tt_action.triggered.connect(self.toggle_theme)
        self.toolbar.addAction(self.tt_action)

        self.toolbar.addSeparator()

        readme_action = QAction("📖", self)
        readme_action.setShortcut(QKeySequence("Ctrl+Shift+R"))
        readme_action.setToolTip("Show Readme")
        readme_action.setStatusTip("Show Readme")
        readme_action.triggered.connect(self.show_readme)
        self.toolbar.addAction(readme_action)

        spacer = QWidget()
        spacer.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Preferred)
        spacer.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.toolbar.addWidget(spacer)

        exit_action = QAction("⇥", self)
        exit_action.setShortcut(QKeySequence("Ctrl+Q"))
        exit_action.setToolTip("Quit qtCalc")
        exit_action.setStatusTip("Quit qtCalc")
        exit_action.triggered.connect(self.exit)
        self.toolbar.addAction(exit_action)

        self.log.exit("define_actions")

    #
    # -----------------------------------------------
    # Evaluate a 2D curve
    # -----------------------------------------------
    #

    def evaluate_curve(self, expression, x_start, x_end, x_steps):
        log_str = f"evaluate_curve('{expression}',"
        log_str += f"x_start={x_start},x_end={x_end},x_steps={x_steps})"
        self.log.entry(log_str)

        X = np.linspace(x_start, x_end, x_steps)
        raw_Y = []

        self.log.write(f"X=\n{pprint.pformat(X)}")

        for x in X:
            y = self.evaluate_expression(expression, x=x)
            if y is None:
                self.log.error(f"x,y={x},{y}")
                raw_Y.append(0.0)
            else:
                raw_Y.append(float(y))
        self.log.write(f"raw_Y=\n{pprint.pformat(raw_Y)}")

        Y = np.array(raw_Y, dtype=float)
        self.log.write(f"Y=\n{pprint.pformat(Y)}")

        self.plot_2d.plot_curve(X, Y)

        self.log.exit("evaluate_curve")

    #
    # -----------------------------------------------
    # Handle the calculation when the "=" button is pressed
    # -----------------------------------------------
    #

    def evaluate_expression(self, expression, x=None, y=None):
        self.log.entry(f"evaluate_expression('{expression}',x={x},y={y})")

        if x is not None:
            self.variables['x'] = x
            self.log.write(f"self.variables['x']={self.variables['x']}")
        if y is not None:
            self.variables['y'] = y
            self.log.write(f"self.variables['y']={self.variables['y']}")

        try:

            token_spec = r'\d+(?:\.\d+)?(?:[eE][+-]?\d+)?|[a-zA-Z_]\w*|[\+\-\*\/\^\!\%\(\)bh,]'
            raw_tokens = re.findall(token_spec, expression)
            self.log.write(f"raw_tokens={pprint.pformat(raw_tokens)}")

            #
            # Implement implicit multiplication
            #

            num_regex = re.compile(r'^\d+(?:\.\d+)?(?:[eE][+-]?\d+)?$')

            def is_value_end(tok):
                return bool(num_regex.match(tok)) or tok in self.variables or tok == ')'

            def is_value_start(tok):
                return (
                    bool(num_regex.match(tok))
                    or tok in self.variables
                    or tok in self.functions
                    or tok == '('
                )

            tokens = []
            for i, tok in enumerate(raw_tokens):
                if i > 0 and is_value_end(raw_tokens[i - 1]) and is_value_start(tok):
                    tokens.append('*')
                tokens.append(tok)
            self.log.write(f"tokens={pprint.pformat(tokens)}")

            # Implement unary minus
            processed_tokens = []
            for i, tok in enumerate(tokens):
                if tok == '-' and (i == 0 or tokens[i-1] in self.infix_operators or tokens[i-1] in ('(', ',')):
                    processed_tokens.append('0')
                processed_tokens.append(tok)
            self.log.write(f"processed_tokens={pprint.pformat(processed_tokens)}")

            shunting_yard_output = self.shunting_yard(processed_tokens)
            self.log.write(f"shunting_yard_output={pprint.pformat(shunting_yard_output)}")

            raw_result = self.evaluate_rpn(shunting_yard_output)
            self.log.write(f"raw_result={raw_result}")

            if isinstance(raw_result, str):
                if 'b' in raw_result:
                    self.result = raw_result
                    self.log.write("Result is a binary number.")
            else:
                cleaned = float(f"{raw_result:.16g}")
                if cleaned.is_integer() and abs(cleaned) < 1e15:
                    self.result = int(cleaned)
                else:
                    self.result = cleaned
            self.log.write(f"self.result={self.result}")

            if x is None and y is None:

                self.expression_to_history(expression, "=")

                # Show result of expression
                expression = f"{self.result}"
                self.status_lbl.setText("Ready")
                self.expression_line.setText(expression)
                self.log.write(f"expression={expression}")

        except ZeroDivisionError:
            self.error_sound.play()
            error_log = f"{expression} -> Error: Division by zero!"
            self.expression_to_history(error_log, "Error")

        except IndexError:
            self.error_sound.play()
            error_log = f"{expression} -> Error: Insufficient operands or parentheses!"
            self.expression_to_history(error_log, "Error")

        except Exception as e:
            self.error_sound.play()
            error_log = f"{expression} -> Error: {str(e)}"
            self.expression_to_history(error_log, "Error")

        self.log.exit("evaluate_expression")
        if self.result is None:
            return
        return self.result

    #
    # -----------------------------------------------
    # Evaluate Reverse Polish Notation
    # -----------------------------------------------
    #

    def evaluate_rpn(self, postfix_tokens):
        self.log.entry(f"evaluate_rpn({pprint.pformat(postfix_tokens)})")

        stack = []

        for token in postfix_tokens:

            if isinstance(token, (int, float)):

                stack.append(token)

            elif token in self.postfix_operators:

                # '%', '!', 'b', 'h'
                if len(stack) < 1:
                    self.error_sound.play()
                    raise IndexError("To few operands for operator!")
                a = stack.pop()
                if token == '%':
                    stack.append(Percent(a))
                elif token == '!':
                    stack.append(self.fac(a))
                elif token == 'b':
                    a_string = str(int(a))
                    stack.append(int(a_string, 2))

            elif token in self.infix_operators:

                # '+', '-', '*', '/', '^'

                if len(stack) < 2:
                    self.error_sound.play()
                    raise IndexError("To few operands for operator!")

                b = stack.pop()
                a = stack.pop()

                if isinstance(a, Percent):
                    a = a.value / 100.0

                if isinstance(b, Percent):
                    if token == '+':
                        # 100 + 10% -> 100 + (100 * 0.10) = 110
                        stack.append(a + (a * (b.value / 100.0)))
                    elif token == '-':
                        # 100 - 10% -> 100 - (100 * 0.10) = 90
                        stack.append(a - (a * (b.value / 100.0)))
                    elif token == '*':
                        # 100 * 10% -> 100 * 0.10 = 10
                        stack.append(a * (b.value / 100.0))
                    elif token == '/':
                        # 100 / 10% -> 100 / 0.10 = 1000
                        stack.append(a / (b.value / 100.0))

                else:

                    if token == '+':
                        stack.append(a + b)
                    elif token == '-':
                        stack.append(a - b)
                    elif token == '*':
                        stack.append(a * b)
                    elif token == '/':
                        stack.append(a / b)
                    elif token == '^':
                        stack.append(a ** b)

            elif token in self.functions:

                func, num_args = self.functions[token]

                if len(stack) < num_args:
                    self.error_sound.play()
                    raise IndexError(f"Too few operands for function {token}!")

                if num_args == 1:
                    a = stack.pop()
                    self.log.write(f"token(a)={token}({a})")
                    if token in self.trig_functions and self.DEG:
                        # Trigonometric functions need radians values
                        a = math.radians(a)
                        self.log.write(f"token(a)={token}({a})")
                    stack.append(func(a))
                elif num_args == 2:
                    b = stack.pop()
                    a = stack.pop()
                    stack.append(func(a, b))

            self.log.write(f"stack={pprint.pformat(stack)})")

        # Check for lonesome percentage value at the beginning
        result = stack[0]
        self.log.exit("evaluate_rpn")
        return result.value / 100.0 if isinstance(result, Percent) else result

    #
    # -----------------------------------------------
    # Evaluate a surface expression
    # -----------------------------------------------
    #

    def evaluate_surface(
            self,
            expression,
            x_start, x_end, x_steps,
            y_start, y_end, y_steps
        ):
        log_str = f"evaluate_surface('{expression}',"
        log_str += f"x_start={x_start},x_end={x_end},x_steps={x_steps},"
        log_str += f"y_start={y_start},y_end={y_end},y_steps={y_steps})"
        self.log.entry(log_str)

        x = np.linspace(x_start, x_end, x_steps)
        self.log.write(f"x=\n{pprint.pformat(x)}")

        y = np.linspace(y_start, y_end, y_steps)
        self.log.write(f"y=\n{pprint.pformat(y)}")

        X, Y = np.meshgrid(x, y)
        self.log.write(f"X=\n{pprint.pformat(X)}")
        self.log.write(f"Y=\n{pprint.pformat(Y)}")

        Z = np.zeros((len(X), len(Y)))
        for ix in range(len(X)):
            for iy in range(len(Y)):
                x_val = float(x[ix])  # NumPy float to Python float!
                y_val = float(y[iy])  # NumPy float to Python float!
                Z[ix, iy] = self.evaluate_expression(expression, x=x_val, y=y_val)
                self.log.write(f"x,y,z={x_val},{y_val},{Z[ix, iy]}")
        self.log.write(f"Z=\n{pprint.pformat(Z)}")

        self.plot_3d.plot_surface(X, Y, Z)

        self.log.exit("evaluate_surface")

    #
    # -----------------------------------------------
    # Handle filter events
    # -----------------------------------------------
    #

    def eventFilter(self, watched, event):
        self.log.entry("eventFilter(watched, event)")

        if event.type() == QEvent.Type.StatusTip:
            self.status_lbl.setText(event.tip())
            self.log.exit("eventFilter")
            return True

        self.log.exit("eventFilter")
        return super().eventFilter(watched, event)

    #
    # -----------------------------------------------
    # Exit the application
    # -----------------------------------------------
    #

    def exit(self):
        self.log.entry("exit()")

        exit_dlg = QMessageBox(self)
        exit_dlg.setWindowTitle("Exit the application")
        exit_dlg.setText("Exit the application?")
        exit_dlg.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
        exit_dlg.setIcon(QMessageBox.Question)
        button = exit_dlg.exec()

        if button == QMessageBox.No:
            self.log.exit("exit")
            return

        self.log.exit("exit")
        app.quit()

    #
    # -----------------------------------------------
    # Add current expression to history list
    # -----------------------------------------------
    #

    def expression_to_history(self, history_text, appendix):
        self.log.entry(f"expression_to_history({history_text},{appendix})")

        if appendix == "Error":
            self.status_lbl.setText(history_text)
            self.log.error(history_text)
            if self.variables['x'] == 'x' or self.variables['y'] == 'y':
                item = QListWidgetItem(history_text)
                item.setBackground(QBrush(QColor("red")))
                item.setForeground(QColor("white"))
                self.history_list.addItem(item)
                self.history_item += 1
                self.expression_line.setText("")
                self.log.write("Errorneous expression stored in history.")
            self.log.exit("expression_to_history")
            return

        if appendix == "=":
            history_text += f"={self.result}"
            self.log.write("Expression and result stored in history.")
        else:
            history_text += "=Plot"
            self.log.write("Expression and plot hint stored in history.")
        final_history_text = re.sub(r'(.{78})', r'\1' + '\n', history_text)
        item = QListWidgetItem(final_history_text)
        self.log.write(f"final_history_text={final_history_text}")

        if self.history_item % 2 == 0:
            item.setBackground(QColor("white"))
            item.setForeground(QColor(94, 94, 94))
            self.log.write("Color of history line = 'white'.")
        else:
            item.setBackground(QColor(94, 94, 94))
            item.setForeground(QColor("white"))
            self.log.write("Color of history line = '94,94,94'.")
        self.history_list.addItem(item)
        self.history_item += 1

        self.log.exit("expression_to_history")

    #
    # -----------------------------------------------
    # Calculate the factorial of a number
    # -----------------------------------------------
    #

    def fac(self, number):
        self.log.entry(f"fac({number})")

        if number < 0:
            self.log.exit("fac")
            self.error_sound.play()
            raise ValueError("Factorial is not defined for negative numbers!")

        fractional, integer = math.modf(number)

        if fractional == 0.0:
            self.log.exit("fac")
            return math.integer.factorial(int(integer))

        self.log.exit("fac")
        self.error_sound.play()
        raise ValueError("Factorial requires an integer, got a float!")

    #
    # -----------------------------------------------
    # Handle the input validation
    # -----------------------------------------------
    #

    def is_input_valid(self, new_char):
        self.log.entry(f"is_input_valid('{new_char}')")

        self.status_lbl.setText(f"Validating input '{new_char}'")

        expression = self.expression_line.text()
        last_char = expression[-1] if expression else ""

        infix_list   = list(self.infix_operators.keys())
        postfix_list = list(self.postfix_operators)

        def reject(reason):
            self.error_sound.play()
            msg = f"Validation is blocking: {reason}"
            self.status_lbl.setText(msg)
            self.log.warning(msg)
            self.log.exit("is_input_valid")
            return False

        if new_char == "=":

            if not expression:
                self.error_sound.play()
                return reject("Empty expression!")
            if last_char in infix_list or last_char in ("(", ","):
                self.error_sound.play()
                return reject(f"Expression cannot end with '{last_char}'!")
            if expression.count("(") != expression.count(")"):
                self.error_sound.play()
                return reject("Unclosed parentheses!")

        else:

            if not expression:
                if (
                    new_char in self.powers
                    or new_char in postfix_list
                    or new_char in (")", ",")
                ):
                    return reject(f"Invalid start token: {new_char}!")
                if new_char in infix_list and new_char != "-":
                    return reject(f"Operator at start: {new_char}!")

            elif last_char in infix_list:
                if (
                    new_char in infix_list
                    or new_char in self.powers
                    or new_char in postfix_list
                ):
                    return reject(f"Invalid operator sequence: {last_char}{new_char}!")
                if new_char in (")", ","):
                    return reject(f"'{new_char}' after operator: {last_char}!")

            elif last_char in ("(", ","):
                if (
                    new_char in self.powers
                    or new_char in postfix_list
                    or new_char in (")", ",")
                ):
                    return reject(f"Invalid token '{new_char}' after '{last_char}'!")
                if new_char in infix_list and new_char != "-":
                    return reject(f"Operator after '{last_char}': {new_char}!")

            elif last_char == ".":
                if (
                    new_char in postfix_list
                    or new_char in infix_list
                    or new_char in self.powers
                ):
                    return reject(f"Invalid token '{new_char}' after decimal point!")

            elif last_char in postfix_list:
                if new_char in postfix_list:
                    return reject(f"Double postfix operator: {last_char}{new_char}!")
                if (
                    new_char.isdigit()
                    or new_char in (".", "(")
                    or new_char in self.variables
                ):
                    return reject(f"Missing operator between '{last_char}' and '{new_char}'!")

            if new_char == ")":
                if expression.count(")") >= expression.count("("):
                    return reject("Too many closing parentheses!")

            if new_char == ".":
                if (
                    last_char == ")"
                    or expression.endswith(tuple(self.variables.keys()))
                ):
                    return reject("Decimal point cannot follow a constant or closing parenthesis!")
                current_number = re.search(r"[\d.]+$", expression)
                if current_number and "." in current_number.group():
                    return reject("Multiple decimal points in one number!")

        self.log.exit("is_input_valid")
        return True

    #
    # -----------------------------------------------
    # Handle special buttons like clear, memory functions, cursor, etc.
    # -----------------------------------------------

    def is_special_button(self, button_name):
        self.log.entry(f"is_special_button(button_name='{button_name}')")

        self.status_lbl.setText("Checking for special button")

        if button_name == "btn_clear":
            self.log.write("---> self.expression_line.setText('')")
            self.expression_line.setText("")
            value = True

        elif button_name == "btn_del":
            cursor_pos = self.expression_line.cursorPosition()
            old_text   = self.expression_line.text()
            new_text   = old_text[:cursor_pos-1] + old_text[cursor_pos:]
            self.expression_line.setText(new_text)
            self.expression_line.setCursorPosition(cursor_pos-1)
            value = True

        elif button_name == "btn_Mplus":
            self.log.write("---> self.memory_list.addItem(f'{self.result}')")
            if hasattr(self, 'result') and self.result is not None:
                self.memory_list.addItem(f"{self.result}")
                self.memory_index += 1
                self.memory_list.setCurrentIndex(self.memory_index)
            value = True

        elif button_name == "btn_MC":
            self.log.write("---> self.memory_list.clear()")
            self.memory_list.clear()
            self.memory_index = -1
            value = True

        elif button_name == "btn_MR":
            # Recall value from memory and
            # build it into the current expression
            self.log.write("Recall value from memory.")
            if self.memory_list.currentText() != "":
                mem_value = self.memory_list.currentText()
                cursor_pos = self.expression_line.cursorPosition()
                old_text = self.expression_line.text()
                new_text = old_text[:cursor_pos] + mem_value + old_text[cursor_pos:]
                self.expression_line.setText(new_text)
                self.expression_line.setCursorPosition(cursor_pos + len(mem_value))
            value = True

        elif button_name == "btn_left":
            self.log.write("---> self.expression_line.cursorBackward(False)")
            self.expression_line.cursorBackward(False)
            value = True

        elif button_name == "btn_right":
            self.log.write("---> self.expression_line.cursorForward(False)")
            self.expression_line.cursorForward(False)
            value = True

        elif button_name == "btn_plot":
            self.log.write("---> self.plot_expression()")
            self.plot_expression()
            value = True

        elif button_name == "btn_2nd":
            self.log.write("---> self.toggle_the_2nd()")
            self.toggle_the_2nd()
            value = True

        else:
            value = False

        self.log.write(f"value={value}")

        self.log.exit("is_special_button")
        return value

    #
    # -----------------------------------------------
    # Handle key press events
    # -----------------------------------------------
    #

    def keyPressEvent(self, event):
        self.log.entry("keyPressEvent({event})")

        self.btn_key_sound.play()

        key_text = event.text()
        self.log.write(f"event.text()='{event.text()}'")
        self.log.write(f"event.key()='{event.key()}'")
        self.log.write(f"Native='{event.nativeVirtualKey()}'")

        matched_btn_name = None

        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Equal):

            self.log.write(f"Qt.Key={event.key()}")

            if self.history_list.hasFocus():

                # Item in history list selected and triggered to include it in
                # current expression.
                current_item = self.history_list.currentItem()
                self.log.write(f"current_item={current_item}")
                self.on_item_double_clicked(current_item)
                self.log.exit("keyPressEvent")
                return

            else:

                matched_btn_name = "btn_equal"
                self.log.write(f"(Qt.Key)matched_btn_name={matched_btn_name}")

                expression = self.expression_line.text()
                if "x" in expression:
                    # At least one unknown variable --> 2D/3D-plot
                    self.plot_expression()
                else:
                    self.evaluate_expression(expression)
                self.log.exit("keyPressEvent")
                return

        elif key_text:
            for button_name, character in self.buttons.items():
                if key_text == character:
                    matched_btn_name = button_name
                    break

        self.log.write(f"matched_btn_name={matched_btn_name}")
        if matched_btn_name:
            button_object = getattr(self, matched_btn_name, None)
            if button_object:
                button_object.click()
                self.log.write(f"matched_btn_name={matched_btn_name}")
                event.accept()
                self.log.exit("keyPressEvent")
                return

        super().keyPressEvent(event)

        self.log.exit("keyPressEvent")

    #
    # -----------------------------------------------
    # Handle button click events
    # -----------------------------------------------
    #

    def on_button_clicked(self):
        self.log.entry("on_button_clicked()")

        button = self.sender()
        button_name = button.objectName()
        self.log.write(f"button_name='{button_name}'")
        if self.is_special_button(button_name):
            self.log.write(f"is_special_button({button_name})=True")
            self.log.exit("on_button_clicked")
            return

        new_char = self.buttons[button_name]
        self.log.write(f"new_char='{new_char}'")
        if not self.is_input_valid(new_char):
            self.log.warning(f"is_input_valid({new_char})=False")
            self.log.exit("on_button_clicked")
            return

        self.update_expression(new_char)

        if new_char == "=":
            self.result = None
            expression = self.expression_line.text()
            if "x" in expression:
                self.log.write("At least one unknown variable --> 2D/3D-plot")
                self.plot_expression()
            else:
                self.log.write("Trigger evaluation of expression.")
                self.evaluate_expression(expression)

        self.log.exit("on_button_clicked")

    #
    # -----------------------------------------------
    # Handle double-click events on history items
    # -----------------------------------------------

    def on_item_double_clicked(self, item):
        self.log.entry("on_item_double_clicked(item)")
        self.log.write(f"item.text()={item.text()}")

        if "=" in item.text():
            # Copy text just before "=" and attach it to the current expression.
            insert_text = item.text().split("=", 1)[0]
            self.log.write(f"insert_text={insert_text}")
        else:
            # Errorneous expression will be ignored.
            self.error_sound.play()
            self.status_lbl.setText("Errorneous expression ignored!")
            self.log.write("Errorneous expression ignored!")
            self.log.exit("on_item_double_clicked")
            return

        cursor_pos = self.expression_line.cursorPosition()
        old_text   = self.expression_line.text()
        new_text   = old_text[:cursor_pos] + insert_text + old_text[cursor_pos:]
        self.log.write(f"cursor_pos={cursor_pos}")
        self.log.write(f"old_text={old_text}")
        self.log.write(f"new_text={new_text}")

        self.expression_line.setText(new_text)
        self.expression_line.setCursorPosition(cursor_pos + len(insert_text))

        self.log.exit("on_item_double_clicked")

    #
    # -----------------------------------------------
    # Plot the expression in a new window (2D or 3D)
    # -----------------------------------------------
    #

    def plot_expression(self):
        self.log.entry("plot_expression()")

        self.curve   = False
        self.surface = False

        # Check if at least variable 'x' exists.
        expression  = self.expression_line.text()
        if "x" not in expression:
            self.error_sound.play()
            self.status_lbl.setText("Missing primary variable 'x'")
            self.log.warning("Missing primary variable 'x'!")
            self.log.exit("plot_expression")
            return

        # Use '=' as equivalent to 'Plot' button.
        new_char = "="
        if not self.is_input_valid(new_char):
            self.error_sound.play()
            self.status_lbl.setText("Expression is not valid!")
            self.log.warning("is_input_valid(=)=False")
            self.log.exit("plot_expression")
            return

        if "x" in expression and "y" in expression:
            self.surface = True
            self.log.write(f"self.surface={self.surface}")
            if not hasattr(self, 'plot_3d'):
                # Start new window to draw the expression: 3D
                self.log.write("Start new window to draw the expression: 3D")
                self.plot_3d = PlotWindow(expression, self.curve, self.surface)
                self.plot_3d.eval_curve.connect(self.evaluate_curve)
                self.plot_3d.eval_surface.connect(self.evaluate_surface)
                self.plot_3d.show()
                self.is_3d_visible = True
            elif self.plot_3d is not None:
                if not self.plot_3d.isVisible():
                    self.plot_3d.show()
                else:
                    self.plot_3d.raise_()
                self.plot_3d.activateWindow()
                self.plot_3d.add_plot(expression)
            else:
                self.error_sound.play()
                self.status_lbl.setText("Internal error: plotting not available!")
                self.log.error("Internal error: plotting not available!")
        else:
            self.curve = True
            self.log.write(f"self.curve={self.curve}")
            if not hasattr(self, 'plot_2d'):
                # Start new window to draw the expression: 2D
                self.log.write("Start new window to draw the expression: 2D")
                self.plot_2d = PlotWindow(expression, self.curve, self.surface)
                self.plot_2d.eval_curve.connect(self.evaluate_curve)
                self.plot_2d.eval_surface.connect(self.evaluate_surface)
                self.plot_2d.show()
                self.is_2d_visible = True
            elif self.plot_2d is not None:
                if not self.plot_2d.isVisible():
                    self.plot_2d.show()
                else:
                    self.plot_2d.raise_()
                self.plot_2d.activateWindow()
                self.plot_2d.add_plot(expression)
            else:
                self.error_sound.play()
                self.status_lbl.setText("Internal error: plotting not available!")
                self.log.error("Internal error: plotting not available!")

        self.expression_to_history(expression, "Plot")

        self.log.exit("plot_expression")

    #
    # -----------------------------------------------
    # Preload sounds
    # -----------------------------------------------
    #

    def preload_sounds(self):
        self.log.entry("preload_sounds()")

        self.error_sound = QSoundEffect()
        self.error_sound.setSource(
            QUrl.fromLocalFile(":/ui/error.wav")
        )
        self.error_sound.setVolume(1.0)

        self.btn_key_sound = QSoundEffect()
        self.btn_key_sound.setSource(
            QUrl.fromLocalFile(":/ui/btn_key.wav")
        )
        self.btn_key_sound.setVolume(1.0)

        self.toggle_sound = QSoundEffect()
        self.toggle_sound.setSource(
            QUrl.fromLocalFile(":/ui/toggle.wav")
        )
        self.toggle_sound.setVolume(1.0)

        self.sound = True

        self.log.exit("preload_sounds")

    #
    # -----------------------------------------------
    # Set the font for all widgets depending on the OS
    # -----------------------------------------------
    #

    def set_font_for_widgets(self):
        self.log.entry("set_font_for_widgets()")

        mono_font_id = QFontDatabase.addApplicationFont(":/ui/BPdotsBold.otf")
        if mono_font_id != -1:
            mono_font = QFontDatabase.applicationFontFamilies(mono_font_id)[0]

        all_buttons = self.findChildren(QPushButton)

        if OS_NAME.lower() == "darwin":

            for button in all_buttons:
                if button != self.btn_RAD and button != self.btn_DEG:
                    button.setFont(make_font(size_delta=8))

            for action in self.toolbar.actions():
                tool_button = self.toolbar.widgetForAction(action)
                if isinstance(tool_button, QToolButton):
                    tool_button.setFont(make_font(size_delta=7))

            mono = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
            mono.setPointSize(app.font().pointSize()+2)
            mono.setWeight(QFont.Weight.Normal)
            self.history_list.setFont(mono)

            if mono_font_id != -1:
                self.expression_line.setFont(QFont(mono_font, app.font().pointSize()+12))
            else:
                mono = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
                mono.setPointSize(app.font().pointSize()+12)
                mono.setWeight(QFont.Weight.DemiBold)
                self.expression_line.setFont(mono)

            mono = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
            mono.setPointSize(app.font().pointSize()+4)
            mono.setWeight(QFont.Weight.Normal)
            self.memory_list.setFont(mono)

        elif OS_NAME.lower() == "windows":

            for button in all_buttons:
                if button != self.btn_RAD and button != self.btn_DEG:
                    button.setFont(make_font(size_delta=5))

            for action in self.toolbar.actions():
                tool_button = self.toolbar.widgetForAction(action)
                if isinstance(tool_button, QToolButton):
                    tool_button.setFont(make_font(size_delta=5))

            mono = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
            mono.setPointSize(app.font().pointSize()+2)
            mono.setWeight(QFont.Weight.Bold)
            self.history_list.setFont(mono)

            if mono_font_id != -1:
                self.expression_line.setFont(QFont(mono_font, app.font().pointSize()+8))
            else:
                mono = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
                mono.setPointSize(app.font().pointSize()+8)
                mono.setWeight(QFont.Weight.DemiBold)
                self.expression_line.setFont(mono)

            mono = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
            mono.setPointSize(app.font().pointSize()+3)
            mono.setWeight(QFont.Weight.DemiBold)
            self.memory_list.setFont(mono)

        else:
            # OS_NAME.lower() == "linux"

            for button in all_buttons:
                if button != self.btn_RAD and button != self.btn_DEG:
                    button.setFont(make_font(size_delta=8))

            for action in self.toolbar.actions():
                tool_button = self.toolbar.widgetForAction(action)
                if isinstance(tool_button, QToolButton):
                    tool_button.setFont(make_font(size_delta=7))

            mono = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
            mono.setPointSize(app.font().pointSize()+2)
            mono.setWeight(QFont.Weight.Normal)
            self.history_list.setFont(mono)

            if mono_font_id != -1:
                self.expression_line.setFont(QFont(mono_font, app.font().pointSize()+15))
            else:
                mono = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
                mono.setPointSize(app.font().pointSize()+10)
                mono.setWeight(QFont.Weight.DemiBold)
                self.expression_line.setFont(mono)

            mono = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
            mono.setPointSize(app.font().pointSize()+4)
            mono.setWeight(QFont.Weight.Normal)
            self.memory_list.setFont(mono)

        self.toolbar.adjustSize()

        self.log.exit("set_font_for_widgets")

    #
    # -----------------------------------------------
    # Show the README file
    # -----------------------------------------------
    #

    def show_readme(self):
        self.log.entry("show_readme()")

        readme_file = QFile(":/README.html")
        dialog = ReadmeDialog(readme_file, self)
        dialog.exec()

        self.log.exit("show_readme")

    #
    # -----------------------------------------------
    # Shunting Yard Algorithm
    # -----------------------------------------------
    #

    def shunting_yard(self, tokens):
        self.log.entry(f"shunting_yard(tokens={pprint.pformat(tokens)})")

        output = []
        operator = []

        for token in tokens:
            if re.match(r'^\d+(?:\.\d+)?(?:[eE][+-]?\d+)?$', token):
                # Token is a number, convert it to float
                output.append(float(token))

            elif token in self.variables:
                # Token is a predefined constant or variable
                output.append(self.variables[token])

            elif token in self.functions:
                # Token is a function, push it onto the operator stack
                operator.append(token)

            elif token == ',':
                # Token is a comma, used to separate arguments in functions
                while operator and operator[-1] != '(':
                    output.append(operator.pop())

            elif token in self.infix_operators:
                # Token is an operator
                p1, a1 = self.infix_operators[token]
                while operator and operator[-1] in self.infix_operators:
                    p2, _ = self.infix_operators[operator[-1]]
                    if (a1 and p1 <= p2) or (not a1 and p1 < p2):
                        output.append(operator.pop())
                    else:
                        break
                operator.append(token)

            elif token in self.postfix_operators:
                output.append(token)

            elif token == '(':
                # Token is an opening parenthesis
                operator.append(token)

            elif token == ')':
                # Token is a closing parenthesis
                while operator and operator[-1] != '(':
                    output.append(operator.pop())
                if operator and operator[-1] == '(':
                    operator.pop()
                if operator and operator[-1] in self.functions:
                    output.append(operator.pop())

            self.log.write(f"operator={pprint.pformat(operator)})")
            self.log.write(f"output={pprint.pformat(output)})")

        while operator:
            output.append(operator.pop())
            self.log.write(f"output={pprint.pformat(output)})")

        self.log.exit("shunting_yard")
        return output

    #
    # -----------------------------------------------
    # Theme changed by OS
    # -----------------------------------------------
    #

    def theme_changed_by_os(self, scheme):
        self.log.entry("theme_changed_by_os(scheme)")

        self.toggle_theme(True)

        self.log.exit("theme_changed_by_os")

    #
    # -----------------------------------------------
    # Toggle the 2D window
    # -----------------------------------------------
    #

    def toggle_2d_window(self):
        self.log.entry("toggle_2d_window()")

        self.is_2d_visible = not self.is_2d_visible

        if not hasattr(self, 'plot_2d') or self.plot_2d is None:
            self.error_sound.play()
            self.status_lbl.setText("Error: 2D plot window not available!")
            self.log.error("Error: 2D plot window not available!")
            self.log.exit("toggle_2d_window")
            return

        if self.plot_2d is not None and self.is_2d_visible:
            if not self.plot_2d.isVisible():
                self.plot_2d.show()
            else:
                self.plot_2d.raise_()
        else:
            self.plot_2d.hide()

        self.log.exit("toggle_2d_window")

    #
    # -----------------------------------------------
    # Toggle the 3D window
    # -----------------------------------------------
    #

    def toggle_3d_window(self):
        self.log.entry("toggle_3d_window()")

        self.is_3d_visible = not self.is_3d_visible

        if not hasattr(self, 'plot_3d') or self.plot_3d is None:
            self.error_sound.play()
            self.status_lbl.setText("Error: 3D plot window not available!")
            self.log.error("Error: 3D plot window not available!")
            self.log.exit("toggle_3d_window")
            return

        if self.plot_3d is not None and self.is_3d_visible:
            if not self.plot_3d.isVisible():
                self.plot_3d.show()
            else:
                self.plot_3d.raise_()
        else:
            self.plot_3d.hide()

        self.log.exit("toggle_3d_window")

    #
    # -----------------------------------------------
    # Toggle between degree and radian mode
    # -----------------------------------------------
    #

    def toggle_deg_rad(self):
        self.log.entry("deg_rad_toggle")

        button = self.sender()
        button_name = button.objectName()

        if button_name == "btn_DEG" and not self.DEG:
            self.toggle_sound.play()
            self.log.write("Switch to degree.")
            self.DEG = True
            self.btn_DEG.setStyleSheet("""
                background-color: lightgrey;
                color: green;
                border: 1 solid;
                padding: 3;
                """)
            self.RAD = False
            self.btn_RAD.setStyleSheet("""
                background-color: lightgrey;
                color: salmon;
                border: 1 solid;
                padding: 3;
                """)

        if button_name == "btn_RAD" and not self.RAD:
            self.toggle_sound.play()
            self.log.write("Switch to radiant.")
            self.RAD = True
            self.btn_RAD.setStyleSheet("""
                background-color: lightgrey;
                color: green;
                border: 1 solid;
                padding: 3;
                """)
            self.DEG = False
            self.btn_DEG.setStyleSheet("""
                background-color: lightgrey;
                color: salmon;
                border: 1 solid;
                padding: 3;
                """)

        self.log.exit("deg_rad_toggle")

    #
    # -----------------------------------------------
    # Toggle sound on/off
    # -----------------------------------------------
    #

    def toggle_sound_on_off(self):
        self.log.entry("toggle_sound_on_off()")

        if self.sound:
            self.error_sound.setVolume(0.0)
            self.btn_key_sound.setVolume(0.0)
            self.toggle_sound.setVolume(0.0)
            self.toggle_sound_action.setIconText(self.sound_off_code)
            self.sound = False
            self.log.write("Sound is OFF.")
        else:
            self.error_sound.setVolume(1.0)
            self.btn_key_sound.setVolume(1.0)
            self.toggle_sound.setVolume(1.0)
            self.toggle_sound_action.setIconText(self.sound_on_code)
            self.sound = True
            self.log.write("Sound is ON.")

        self.log.exit("toggle_sound_on_off")

    #
    # -----------------------------------------------
    # Toggle the 2nd function
    # -----------------------------------------------
    #

    def toggle_the_2nd(self):
        self.log.entry("toggle_the_2nd()")

        if self.is_2nd:

            self.is_2nd = False

            self.btn_2nd.setStyleSheet("""
                QPushButton {
                    color: white;
                    background-color: rgb(66, 66, 66);
                    }
                """)

            self.btn_10powerX.setObjectName("btn_10powerX")
            self.btn_10powerX.setText("10ˣ")

            self.btn_cbrt.setObjectName("btn_cbrt")
            self.btn_cbrt.setText("∛")

            self.btn_cos.setObjectName("btn_cos")
            self.btn_cos.setText("cos")

            self.btn_cosh.setObjectName("btn_cosh")
            self.btn_cosh.setText("cosh")

            self.btn_cube.setObjectName("btn_cube")
            self.btn_cube.setText("x³")

            self.btn_lg2.setObjectName("btn_lg2")
            self.btn_lg2.setText("lg2")

            self.btn_ln.setObjectName("btn_ln")
            self.btn_ln.setText("ln")

            self.btn_log.setObjectName("btn_log")
            self.btn_log.setText("log")

            self.btn_max.setObjectName("btn_max")
            self.btn_max.setText("max")

            self.btn_min.setObjectName("btn_min")
            self.btn_min.setText("min")

            self.btn_sin.setObjectName("btn_sin")
            self.btn_sin.setText("sin")

            self.btn_sinh.setObjectName("btn_sinh")
            self.btn_sinh.setText("sinh")

            self.btn_sqrt.setObjectName("btn_sqrt")
            self.btn_sqrt.setText("√")

            self.btn_YrootX.setObjectName("btn_YrootX")
            self.btn_YrootX.setText("ʸ√x")

            self.btn_square.setObjectName("btn_square")
            self.btn_square.setText("x²")

            self.btn_tan.setObjectName("btn_tan")
            self.btn_tan.setText("tan")

            self.btn_tanh.setObjectName("btn_tanh")
            self.btn_tanh.setText("tanh")

            self.btn_XpowerY.setObjectName("btn_XpowerY")
            self.btn_XpowerY.setText("xʸ")

        else:

            self.is_2nd = True

            self.btn_2nd.setStyleSheet("""
                QPushButton {
                    color: white;
                    background-color: green;
                    }
                """)

            self.btn_10powerX.setObjectName("btn_percent")
            self.btn_10powerX.setText("%")

            self.btn_cbrt.setObjectName("btn_OR")
            self.btn_cbrt.setText("OR")

            self.btn_cos.setObjectName("btn_acos")
            self.btn_cos.setText("acos")

            self.btn_cosh.setObjectName("btn_acosh")
            self.btn_cosh.setText("acosh")

            self.btn_cube.setObjectName("btn_LShift")
            self.btn_cube.setText("<<")

            self.btn_lg2.setObjectName("btn_bin")
            self.btn_lg2.setText("bin")

            self.btn_ln.setObjectName("btn_is_bin")
            self.btn_ln.setText("is bin")

            self.btn_log.setObjectName("btn_fac")
            self.btn_log.setText("n!")

            self.btn_max.setObjectName("btn_gamma")
            self.btn_max.setText("Γ")

            self.btn_min.setObjectName("btn_erf")
            self.btn_min.setText("erf")

            self.btn_sin.setObjectName("btn_asin")
            self.btn_sin.setText("asin")

            self.btn_sinh.setObjectName("btn_asinh")
            self.btn_sinh.setText("asinh")

            self.btn_sqrt.setObjectName("btn_AND")
            self.btn_sqrt.setText("AND")

            self.btn_YrootX.setObjectName("btn_XOR")
            self.btn_YrootX.setText("XOR")

            self.btn_square.setObjectName("btn_NOT")
            self.btn_square.setText("NOT")

            self.btn_tan.setObjectName("btn_atan")
            self.btn_tan.setText("atan")

            self.btn_tanh.setObjectName("btn_atanh")
            self.btn_tanh.setText("atanh")

            self.btn_XpowerY.setObjectName("btn_RShift")
            self.btn_XpowerY.setText(">>")

        self.log.exit("toggle_the_2nd")

    #
    # -----------------------------------------------
    # Toggle the theme
    # -----------------------------------------------
    #

    def toggle_theme(self, use_sytem_theme=False):
        self.log.entry(f"toggle_theme({use_sytem_theme})")

        # 🔲 🔳

        if not use_sytem_theme:
            self.theme_userdefined = True

        if self.theme_userdefined and use_sytem_theme:
            self.log.exit("toggle_theme")
            return

        if use_sytem_theme:
            self.current_theme = app.styleHints().colorScheme()
        else:
            if self.current_theme == Qt.ColorScheme.Light:
                self.current_theme = Qt.ColorScheme.Dark
            else:
                self.current_theme = Qt.ColorScheme.Light

        if self.current_theme == Qt.ColorScheme.Light:

            # Load stylesheet from a file
            style_file = QFile(":/ui/light_style.css")
            if style_file.open(QFile.ReadOnly | QFile.Text):
                stream = QTextStream(style_file)
                app.setStyleSheet(stream.readAll())
            else:
                self.log.warning(
                    'WARNING: Stylesheet ":/ui/light_style.css" not found!'
                )

        else:

            # Load stylesheet from a file
            style_file = QFile(":/ui/dark_style.css")
            if style_file.open(QFile.ReadOnly | QFile.Text):
                stream = QTextStream(style_file)
                app.setStyleSheet(stream.readAll())
            else:
                self.log.warning(
                    'WARNING: Stylesheet ":/ui/dark_style.css" not found!'
                )

        self.log.exit("toggle_theme")

    #
    # -----------------------------------------------
    # If new input is valid, update the expression and display it
    # -----------------------------------------------
    #

    def update_expression(self, new_char):
        self.log.entry(f"update_expression(new_char'{new_char}')")

        cursor_pos = self.expression_line.cursorPosition()
        self.log.write(f"cursor_pos={cursor_pos}")

        if new_char != "=":
            old_text = self.expression_line.text()
            new_text = old_text[:cursor_pos] + new_char + old_text[cursor_pos:]
            self.expression_line.setText(new_text)
            self.expression_line.setCursorPosition(cursor_pos + len(new_char))
            self.log.write(f"old_text={old_text}")
            self.log.write(f"new_text={new_text}")

        expression = self.expression_line.text()
        cursor_pos = self.expression_line.cursorPosition()
        self.log.write(f"cursor_pos={cursor_pos}")
        self.log.write(f"expression={expression}")

        self.log.exit("update_expression")

    #
    # -----------------------------------------------
    # Calculate the y-th root of x
    # -----------------------------------------------
    #

    def yth_root_of_x(self, x, y):
        self.log.entry(f"yth_root_of_x(x={x},y={y})")

        if x < 0 and y % 2 != 0:
            self.log.exit("yth_root_of_x")
            return (math.pow((-x), (1 / y)) * -1.0)
        self.log.exit("yth_root_of_x")
        return math.pow(x, (1 / y))


#
# -----------------------------------------------
# The application runs until the window will be closed
# -----------------------------------------------
#

if __name__ == "__main__":

    # -----------------------------------------------
    # Detect OS and architecture
    # -----------------------------------------------

    OS_NAME, OS_ARCH = detect_system_architecture()

    print()
    starting_string = f"Starting '{APP_NAME} {APP_VERSION}' "
    starting_string += f"on OS: {OS_NAME} (architecture: {OS_ARCH})"
    print(starting_string)

    welcome_string = f"Welcome to '{APP_NAME}-{APP_VERSION}'"

    # -----------------------------------------------
    # Parse command-line arguments

    parser = argparse.ArgumentParser(description=welcome_string)

    # Add an argument to accept a debug level (0 for no debug, 1 for debug)
    parser.add_argument(
        "-d", "--debug", type=int, default=0,
        help="Write debug information (0 for no debug (default), 1 for debug)"
    )

    # Add an argument to accept an initial expression for evaluation or plotting
    help_text = "Set the initial expression within parentheses, "
    help_text += "e.g. -e '(x^2+y^2)^0.5' or -e 'sin(x)'"
    parser.add_argument(
        "-e", "--expression", type=str, default="", help=help_text
    )

    args = parser.parse_args()

    # -----------------------------------------------
    # Configure logging based on the debug argument
    # -----------------------------------------------

    if args.debug == 0:

        print("No debug information!")
        pylog.basicConfig(level=pylog.ERROR)

    else:

        log_dir = user_log_path(APP_NAME, "OdysseusLSe")
        print(f"Directory for log: {log_dir}")

        try:
            log_dir.mkdir(exist_ok=True, parents=True)
        except BaseException as error:
            print(f"Directory for log: ({error})!")

        log_file = f"{APP_NAME}-{APP_VERSION}.log"
        log_full_path = log_dir.joinpath(log_file)

        print(f"Debug information is written in '{log_file}'")
        pylog.basicConfig(
            filename=log_full_path,
            filemode="w",
            level=pylog.DEBUG,
            style="{",
            format="{asctime} [{levelname:5}] {message}"
        )

    app = QtWidgets.QApplication([])

    app.setStyle('Fusion')
    app.setApplicationName(APP_NAME)

    # -----------------------------------------------
    # Set application font depending on OS
    # -----------------------------------------------

    font = QFontDatabase.systemFont(QFontDatabase.SystemFont.GeneralFont)
    if OS_NAME.lower() == "darwin":
        font.setPointSize(13)
        path_2_icon = APP_M_ICON
    elif OS_NAME.lower() == "windows":
        families = set(QFontDatabase.families())
        if "Segoe UI Variable Text" in families:
            font.setFamilies(["Segoe UI Variable Text", "Segoe UI"])
        else:
            font.setFamilies(["Segoe UI"])
        font.setPointSize(10)
        path_2_icon = APP_W_ICON
    else:
        # OS_NAME.lower() == "linux"
        font.setPointSize(10)
        path_2_icon = APP_L_ICON

    app.setFont(font)

    # -----------------------------------------------
    # Set application icon
    # -----------------------------------------------

    try:
        app.setWindowIcon(QIcon(path_2_icon))
    except Exception:
        print("Cannot load application icon!")

    # -----------------------------------------------
    # Show splash screen if available
    # -----------------------------------------------

    splash = None
    pixmap = QPixmap(":/ui/splash_screen.png")
    if pixmap.isNull():
        print("Splash screen not found: ':/ui/splash_screen.png'")
    else:
        splash = PersistentSplash(pixmap)
        splash.show()
        app.processEvents()

    if args.expression == "":
        window = MainWindow(path_2_icon)
    else:
        window = MainWindow(path_2_icon, expression=args.expression)

    def show_main():
        window.show()
        window.raise_()
        window.activateWindow()
        if splash is not None:
            splash.finish(window)

    QTimer.singleShot(0, lambda: QTimer.singleShot(3000, show_main))

sys.exit(app.exec())
