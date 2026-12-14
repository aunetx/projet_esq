# %% RUN ONCE in the beginning

import pyvisa
import numpy as np
import matplotlib.pyplot as plt
from ThorlabsPM100 import ThorlabsPM100

# VISA resource manager
rm = pyvisa.ResourceManager("@py")

# Thorlabs PM100D
pm_address = "USB0::4883::32888::P0045880::0::INSTR"
pm_inst = rm.open_resource(pm_address, timeout=5000)
power_meter = ThorlabsPM100(inst=pm_inst)

# Keysight DSO-X 2012A
scope_address = "USB0::2391::6041::MY54102539::0::INSTR"
scope = rm.open_resource(scope_address, timeout=15000)

print("Power meter:", pm_inst.query("*IDN?").strip())
print("Oscilloscope:", scope.query("*IDN?").strip())


# %% RUN ONCE in the end

scope.close()
pm_inst.close()
rm.close()
print("Both instruments disconnected.")


# %%

current_table = []
temperature_table = []
power_table = []

# %%

# ==========================================
# 1. THORLABS PM100D: Read optical power
# ==========================================

power = power_meter.read
print(f"Optical power: {power:.6e} W")


# ==========================================
# 2. KEYSIGHT DSO-X 2012A: Acquire waveform
# ==========================================

# Enable both channels
scope.write(":CHANnel1:DISPlay ON")
scope.write(":CHANnel2:DISPlay ON")

# Automatically scale both channels
scope.write(":RUN")
scope.write(":AUToscale CHANnel1,CHANnel2")
scope.query("*OPC?")  # Wait for autoscale to finish

# Capture waveforms
scope.write(":DIGitize CHANnel1,CHANnel2")

# Configure waveform transfer
scope.write(":WAVeform:FORMat BYTE")
scope.write(":WAVeform:POINts:MODE RAW")
scope.write(":WAVeform:POINts 100000")


# Function to acquire and convert a channel
def read_channel(channel):

    scope.write(f":WAVeform:SOURce {channel}")

    # Read preamble
    pre = [float(v) for v in scope.query(
        ":WAVeform:PREamble?"
    ).split(",")]

    xinc, xorg, xref = pre[4:7]
    yinc, yorg, yref = pre[7:10]

    # Read waveform
    raw = scope.query_binary_values(
        ":WAVeform:DATA?",
        datatype="B",
        container=np.array,
        header_fmt="ieee"
    )

    # Convert to physical units
    i = np.arange(len(raw))
    t = (i - xref) * xinc + xorg
    v = (raw.astype(float) - yref) * yinc + yorg

    return t, v


# Acquire both channels
t1, v1 = read_channel("CHANnel1")
t2, v2 = read_channel("CHANnel2")

# Convert Channel 1 voltage to current
conversion_coef_1 = -10 / 500 # V/mA
i1 = v1 / conversion_coef_1
i1_mean = np.mean(i1)

# Convert Channel 2 voltage to temp
conversion_coef_2 = 20
T2 = v2 * conversion_coef_2
T2_mean = np.mean(T2)

# Plot
fig, (ax1, ax2) = plt.subplots(2, figsize=(10, 8))

ax1.plot(t1, i1, label="Channel 1")
ax1.axhline(i1_mean, ls="--", c="black")
print(f"Mean i1 = {i1_mean:4f} mA")
ax1.set_ylabel("Current (mA)")
ax2.plot(t2, T2, label="Channel 2")
ax2.axhline(T2_mean, ls="--", c="black")
print(f"Mean T2 = {T2_mean:4f} °C")
ax2.set_ylabel("Temperature (°C)")

for ax in [ax1, ax2]:
    ax.set_xlabel("Time (s)")
    ax.set_title("Keysight DSO-X 2012A")
    ax.legend()
    ax.grid(True)
fig.tight_layout()

current_table.append(i1_mean)
temperature_table.append(T2_mean)
power_table.append(power)

# %%

fig, (ax1, ax2) = plt.subplots(2, figsize=(10, 8))

ax1.scatter(current_table, np.array(power_table) * 1e3)
ax1.scatter(current_table[-1], np.array(power_table[-1]) * 1e3)
ax1.set_xlabel("Current (mA)")
ax1.set_ylabel("Power (mW)")
ax2.scatter(current_table, temperature_table)
ax2.set_xlabel("Current (mA)")
ax2.set_ylabel("Temperature (°C)")

for ax in [ax1, ax2]:
    ax.grid(True, which="both")
fig.tight_layout()

# %%

import pandas as pd

df = pd.DataFrame({
    "Current (mA)": current_table,
    "Temperature (°C)": temperature_table,
    "Power (mW)": power_table
})

name = "calibration_on_fait_bouger_le_courant"
df.to_csv(f"../../mesures/{name}.csv", index=False)

print(f"Data exported to {name}.csv")