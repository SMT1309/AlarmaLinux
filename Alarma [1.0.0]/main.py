#!/usr/bin/env python3
# Alarma - aplicación de alarma para Linux
# Copyright (C) 2026 Santiago [smt09]
#
# Este programa es software libre: puedes redistribuirlo y/o modificarlo
# bajo los términos de la Licencia Pública General de GNU publicada por la
# Free Software Foundation, ya sea la versión 3 de la Licencia o (a tu
# elección) cualquier versión posterior.
#
# Se distribuye con la esperanza de que sea útil, pero SIN NINGUNA GARANTÍA;
# incluso sin la garantía implícita de COMERCIABILIDAD o IDONEIDAD PARA UN
# PROPÓSITO PARTICULAR. Consulta la Licencia Pública General de GNU para más
# detalles: <https://www.gnu.org/licenses/>.
"""Punto de entrada: arranca la aplicación de alarma."""

from alarmas import Aplicacion


def main():
    app = Aplicacion()
    app.mainloop()


if __name__ == "__main__":
    main()
