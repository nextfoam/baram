#!/usr/bin/env python
# -*- coding: utf-8 -*-

import math

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGroupBox,
    QLabel,
    QLineEdit,
    QVBoxLayout,
)


FLUID_PRESETS = {
    'Air (20 °C)': (1.204, 1.825e-5),
    'Water (20 °C)': (998.2, 1.002e-3),
    'Custom': None,
}


class YPlusCalculatorDialog(QDialog):
    applied = Signal(float, float, int, float)  # firstLayerThickness, totalThickness, nLayers, expansionRatio

    def __init__(self, parent=None, nLayers='3', expansionRatio='1.2'):
        super().__init__(parent)
        self.setWindowTitle(self.tr('y+ Boundary Layer Calculator'))
        self.setMinimumWidth(360)

        self._firstLayerThickness = None
        self._totalThickness = None
        self._nLayers = None
        self._expansionRatio = None

        self._setupUi(nLayers, expansionRatio)
        self._connectSignals()
        self._calculate()

    def _setupUi(self, nLayers, expansionRatio):
        mainLayout = QVBoxLayout(self)

        # --- Flow & Fluid Inputs ---
        inputGroup = QGroupBox(self.tr('Flow && Fluid Conditions'))
        inputForm = QFormLayout(inputGroup)

        self._fluidPreset = QComboBox()
        self._fluidPreset.addItems(list(FLUID_PRESETS.keys()))

        self._velocity = QLineEdit('10.0')
        self._refLength = QLineEdit('1.0')
        self._density = QLineEdit('1.204')
        self._viscosity = QLineEdit('1.825e-5')
        self._targetYPlus = QLineEdit('1.0')
        self._layersInput = QLineEdit(str(nLayers) if nLayers else '3')
        self._ratioInput = QLineEdit(str(expansionRatio) if expansionRatio else '1.2')

        inputForm.addRow(self.tr('Fluid Preset'), self._fluidPreset)
        inputForm.addRow(self.tr('Freestream Velocity U (m/s)'), self._velocity)
        inputForm.addRow(self.tr('Reference Length L (m)'), self._refLength)
        inputForm.addRow(self.tr('Density ρ (kg/m³)'), self._density)
        inputForm.addRow(self.tr('Dynamic Viscosity μ (Pa·s)'), self._viscosity)
        inputForm.addRow(self.tr('Target y+'), self._targetYPlus)
        inputForm.addRow(self.tr('Number of Layers'), self._layersInput)
        inputForm.addRow(self.tr('Expansion Ratio'), self._ratioInput)
        mainLayout.addWidget(inputGroup)

        # --- Calculated Results ---
        resultGroup = QGroupBox(self.tr('Estimated Values (Flat-Plate Turbulent BL)'))
        resultForm = QFormLayout(resultGroup)

        self._reLabel = QLabel('-')
        self._cfLabel = QLabel('-')
        self._dy1Label = QLabel('-')
        self._totalLabel = QLabel('-')

        resultForm.addRow(self.tr('Reynolds Number (Re)'), self._reLabel)
        resultForm.addRow(self.tr('Skin Friction Coeff. (Cf)'), self._cfLabel)
        resultForm.addRow(self.tr('First Layer Thickness (m)'), self._dy1Label)
        resultForm.addRow(self.tr('Total Layer Thickness (m)'), self._totalLabel)
        mainLayout.addWidget(resultGroup)

        # --- Buttons ---
        self._buttonBox = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Apply | QDialogButtonBox.StandardButton.Close
        )
        self._applyButton = self._buttonBox.button(QDialogButtonBox.StandardButton.Apply)
        mainLayout.addWidget(self._buttonBox)

    def _connectSignals(self):
        self._fluidPreset.currentTextChanged.connect(self._onPresetChanged)

        for field in (
            self._velocity,
            self._refLength,
            self._density,
            self._viscosity,
            self._targetYPlus,
            self._layersInput,
            self._ratioInput,
        ):
            field.textChanged.connect(self._calculate)

        self._density.textEdited.connect(self._setCustomPreset)
        self._viscosity.textEdited.connect(self._setCustomPreset)

        self._applyButton.clicked.connect(self._onApply)
        self._buttonBox.rejected.connect(self.reject)

    def _onPresetChanged(self, name):
        values = FLUID_PRESETS.get(name)
        if values is not None:
            rho, mu = values
            self._density.setText(str(rho))
            self._viscosity.setText(f'{mu:.3e}')

    def _setCustomPreset(self):
        if self._fluidPreset.currentText() != 'Custom':
            self._fluidPreset.blockSignals(True)
            self._fluidPreset.setCurrentText('Custom')
            self._fluidPreset.blockSignals(False)

    def _calculate(self):
        try:
            u = float(self._velocity.text())
            length = float(self._refLength.text())
            rho = float(self._density.text())
            mu = float(self._viscosity.text())
            yPlus = float(self._targetYPlus.text())
            nLayers = int(self._layersInput.text())
            ratio = float(self._ratioInput.text())

            if u <= 0 or length <= 0 or rho <= 0 or mu <= 0 or yPlus <= 0 or nLayers < 1 or ratio <= 0:
                raise ValueError

            re = (rho * u * length) / mu
            denom = 2.0 * math.log10(re) - 0.65
            if denom <= 0:
                raise ValueError

            cf = denom ** -2.3
            tauW = 0.5 * cf * rho * (u ** 2)
            uTau = math.sqrt(tauW / rho)

            # First cell height is 2 * y_p (cell-center distance)
            dy1 = 2.0 * (yPlus * mu) / (rho * uTau)

            if math.isclose(ratio, 1.0):
                total = dy1 * nLayers
            else:
                total = dy1 * ((ratio ** nLayers) - 1.0) / (ratio - 1.0)

            self._firstLayerThickness = dy1
            self._totalThickness = total
            self._nLayers = nLayers
            self._expansionRatio = ratio

            self._reLabel.setText(f'{re:.3e}')
            self._cfLabel.setText(f'{cf:.5f}')
            self._dy1Label.setText(f'{dy1:.6g}')
            self._totalLabel.setText(f'{total:.6g}')
            self._applyButton.setEnabled(True)
        except ValueError:
            self._firstLayerThickness = None
            self._reLabel.setText('-')
            self._cfLabel.setText('-')
            self._dy1Label.setText('-')
            self._totalLabel.setText('-')
            self._applyButton.setEnabled(False)

    def _onApply(self):
        if self._firstLayerThickness is not None:
            self.applied.emit(
                self._firstLayerThickness,
                self._totalThickness,
                self._nLayers,
                self._expansionRatio,
            )
            self.accept()
