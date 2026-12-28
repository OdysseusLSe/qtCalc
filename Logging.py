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

import logging as pylog


#
#  -----------------------------------------------
#

class Logging():

    def __init__(self, class_name):
        self.class_name     = class_name
        self.n              = 11  # minimum space

    def entry(self, info, debug=False):
        if not debug:
            return
        self.build_output()
        pylog.debug(f"{self.class_name}: ".ljust(self.n) + "->-" + info)

    def error(self, info, debug=False):
        if not debug:
            return
        self.build_output()
        pylog.debug(f"{self.class_name}: ".ljust(self.n) + "-E-" + info)

    def exit(self, info, debug=False):
        if not debug:
            return
        self.build_output()
        pylog.debug(f"{f"{self.class_name}: ".ljust(self.n)}-<-{info}()")

    def warning(self, info, debug=False):
        if not debug:
            return
        self.build_output()
        pylog.debug(f"{self.class_name}: ".ljust(self.n) + "-W-" + info)

    def write(self, info, debug=False):
        if not debug:
            return
        self.build_output()
        pylog.debug(f"{self.class_name}: ".ljust(self.n) + "---" + info)
