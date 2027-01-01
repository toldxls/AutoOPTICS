"""What every part and every connection on the AutoOPTICS carrier board,
revision H, is for, in plain words. make_explorer.py puts these into the
interactive page (board_explorer.html), one card per part and one per
connection.

PARTS: reference -> (short name, what it is, what it does on this board).
NETS:  net name  -> (short name, what the connection carries).
Both are checked against circuit.py when the page is made, so a part or a
connection added there without a note here stops the build.
"""


def bypass(chip):
    return ("Supply capacitor for " + chip, "A 100 nF ceramic capacitor, right beside the chip it serves.",
            "Holds the 3.3 V supply steady at " + chip + " during the brief gulps of current it takes.")


def hole(where):
    return ("Mounting hole, " + where, "A 3.2 mm hole for an M3 screw, with no copper round it.",
            "One of the four screws that clamp the board between the two halves of the case passes through here.")


def spare(where):
    return ("Spare hole under the ADC breakout, " + where, "A 2.7 mm hole, in line with one of the ADC breakout's own mounting holes.",
            "Nothing is fitted. The breakout is held by its two sockets; the hole is there for a spacer if one is ever wanted.")


def pad(name, what_for):
    return ("Test pad: " + name, "A bare round pad for a meter's probe. Nothing is fitted.", what_for)


PARTS = {
    # ------------------------------------------------------------ the two plug-in boards
    "J10": ("Feather socket, 12-pin row",
            "A strip of twelve sockets, 8.5 mm tall, that the Feather's shorter row of pins pushes into.",
            "Brings in the 5 V from the Feather's USB socket that powers the heater, and the Feather's on/off line. Carries the two "
            "I2C wires, the line that enables the heater supply, the line that resets the cutoff latch, the latch's state on its "
            "way back, the current monitor's alert, and the two pins tied to ground that tell the firmware which board this is."),
    "J11": ("Feather socket, 16-pin row",
            "A strip of sixteen sockets, 8.5 mm tall, for the Feather's longer row of pins.",
            "Carries 3.3 V from the Feather and the Feather's one ground pin, which is the power ground: everything the board takes "
            "from USB goes back through it. Also the DAC line that sets the heater current, three voltages the Feather measures "
            "(the heater's low side, the step-down's input, the input switch's flag) and the lines to the LINK and FAULT lights."),
    "J1": ("ADC breakout socket, analog row",
           "A strip of six sockets for the ADC breakout's analog pins: Ref+, A0, A1, A2, A3, Ref-.",
           "Takes the two sensor voltages, the reference they are measured against, and the sense wire for the sensors' own ground "
           "up to the ADC."),
    "J2": ("ADC breakout socket, power row",
           "A strip of six sockets for the ADC breakout's other pins: VIN, GND, SCL, SDA, DRDY, RESET.",
           "Gives the ADC its 3.3 V and ground and joins it to the I2C wires. The last two pins connect to nothing."),

    # ------------------------------------------------------------ the two sensors
    "J3": ("NTC BLOCK terminal",
           "A two-way screw terminal on the top edge. Wires go in from beyond the edge.",
           "The temperature sensor in the heated block. One screw is the sensor's signal, the other the sensors' own ground. "
           "The board's over-temperature cutoff watches this terminal, so the block sensor has to be here and nowhere else."),
    "J4": ("NTC OIL terminal",
           "A two-way screw terminal on the top edge, beside the block sensor's.",
           "The temperature sensor that sits in the oil on the cover slip: the temperature the whole instrument exists to control."),
    "R1": ("Reference feed", "A 100 ohm resistor.",
           "Feeds 3.3 V to the reference node that both sensors are powered from. With C1 it filters that supply. The ADC measures "
           "each sensor as a fraction of this same node, so the exact voltage never matters."),
    "C1": ("Reference filter", "A 10 uF ceramic capacitor.",
           "Smooths the reference node behind R1, so that noise on the 3.3 V rail does not reach the sensors."),
    "R2": ("Block sensor's series resistor", "A 100 k resistor, accurate to 0.1 % and steady with temperature.",
           "The top half of the divider whose bottom half is the block sensor. It is ten times the sensor's own resistance on "
           "purpose: so little current flows that the sensor does not warm itself."),
    "R3": ("Oil sensor's series resistor", "A 100 k resistor, accurate to 0.1 % and steady with temperature.",
           "The top half of the divider whose bottom half is the oil sensor. Its accuracy goes straight into the oil temperature."),
    "R9": ("Block input protection", "A 1 k resistor.",
           "Stands between the block sensor's terminal and the ADC's input, so that a static shock on the lead is limited before it "
           "reaches the chip. With C2 it also filters the reading."),
    "R10": ("Oil input protection", "A 1 k resistor.",
            "The same job as R9, for the oil sensor's input."),
    "R11": ("Sense wire protection", "A 1 k resistor.",
            "Joins the sensors' ground to the ADC's A3 input, so that the ADC can measure each sensor against the very point its "
            "return wire lands on."),
    "R8": ("Reference return", "A 1 k resistor.",
           "Takes the ADC's Ref- pin to the sensors' ground through a resistor, so that an ADC breakout plugged in the wrong way "
           "round comes to no harm."),
    "C2": ("Block input filter", "A 10 nF capacitor of the steady C0G kind.",
           "Between the block sensor's input and the sense wire: filters out pickup on the sensor's leads."),
    "C3": ("Oil input filter", "A 10 nF capacitor of the steady C0G kind.",
           "Between the oil sensor's input and the sense wire: filters out pickup on the sensor's leads."),
    "C6": ("Reference bypass", "A 100 nF ceramic capacitor.",
           "Directly across the ADC's two reference pins, so that the reference is quiet right where it is used."),
    "NT2": ("Sensor ground link", "A short bridge of copper, drawn as a part so that the layout keeps it in one place.",
            "The only place the sensors' ground meets the board's quiet ground. Because they meet at one point, no current from "
            "anything else flows along the sensors' return."),
    "TP2": pad("A2", "The ADC's unused A2 input, under the breakout."),

    # ------------------------------------------------------------ the heater's current and voltage, measured
    "U1": ("Current monitor (INA226)",
           "A small chip that measures the tiny voltage across R7 and the voltage of the heater's supply, and reports both over I2C.",
           "Tells the firmware how much current the heater is really taking and whether the heater rail is up. The firmware waits "
           "for the rail before asking for current, and shuts the heater off if the current is not what it asked for."),
    "C5": bypass("the current monitor"),
    "R7": ("Current-measuring resistor", "A 0.05 ohm resistor, in the heater's positive lead.",
           "All the heater current passes through it. The 40 mV or so it drops at full current is what the current monitor reads."),
    "R51": ("Alert pull-up", "A 10 k resistor to 3.3 V.", "Holds the current monitor's alert line high until the chip pulls it low."),

    # ------------------------------------------------------------ power in, from USB
    "F1": ("Input fuse", "A resettable fuse: it goes high-resistance when too much current heats it, and recovers when it cools.",
           "The first thing the 5 V from the Feather's USB pin meets. It is the last resort if everything after it fails short."),
    "D2": ("Input clamp", "A 5 V transient suppressor: a diode that conducts hard above about 6.5 V.",
           "Clips the brief spike that plugging in a live cable can make, before it reaches the input switch."),
    "C42": bypass("the input switch"),
    "U7": ("Input switch with a current limit (TPS2553)",
           "A chip that connects or disconnects the 5 V, and never lets more than a set current through.",
           "Stands between USB and the whole heater supply. It is closed only while the cutoff latch is set, so the heater side "
           "has no power at all until the firmware arms the latch, and loses it the moment anything trips. It holds the current "
           "to about half an amp whatever fails downstream, brings its output up gently, and tells the Feather when it is limiting."),
    "R61": ("Current-limit setting", "A 49.9 k resistor.",
            "Sets the input switch's limit: between 0.47 and 0.57 A."),
    "R62": ("Switch flag pull-up", "A 10 k resistor to 3.3 V.",
            "Holds the input switch's flag line high until the switch pulls it low to say it is limiting or too hot."),
    "C41": ("Filter capacitor, switch side", "A 10 uF ceramic capacitor.",
            "The first half of the input filter. With L2 it keeps the step-down converter's switching ripple from travelling back "
            "up the cable and onto the Feather's 5 V."),
    "L2": ("Filter inductor", "A 2.2 uH shielded inductor, 4 mm square.",
           "The middle of the input filter, between the input switch and the step-down converter."),
    "C20": ("Step-down input capacitor", "A 10 uF ceramic capacitor.",
            "Supplies the sharp pulses of current the step-down converter draws, right at its input pin."),
    "C21": ("Step-down input capacitor, small", "A 100 nF ceramic capacitor, closest of all to the converter's input pin.",
            "Handles the very fastest edges of the converter's switching."),
    "C39": ("Bulk and damping capacitor", "A 47 uF aluminium capacitor, the silver can.",
            "Its own slight resistance damps the input filter, so that the filter cannot ring."),
    "R59": ("Input-voltage divider, upper", "A 20 k resistor.",
            "With R60 it divides the step-down's input voltage by three, small enough for the Feather to measure."),
    "R60": ("Input-voltage divider, lower", "A 10 k resistor.", "The lower half of that divider."),
    "C43": ("Input-voltage filter", "A 100 nF capacitor.", "Steadies the divided voltage for the Feather's measurement."),

    # ------------------------------------------------------------ on and off
    "SW1": ("On/off switch",
            "A push-on, push-off switch lying on the board, its plunger out over the right-hand edge and through the case wall.",
            "Pushed in, the instrument is on. Out, it holds the Feather's enable line low: the Feather's 3.3 V regulator turns off, "
            "and with it the latch, the input switch and the heater supply."),
    "R63": ("Switch series resistor", "A 100 ohm resistor.",
            "Limits the current when the switch closes onto the charged enable line."),
    "C44": ("Enable line filter", "A 100 nF ceramic capacitor on the Feather's enable line.",
            "Keeps stray pickup on the long enable line from switching the instrument off. It is small on purpose: it sits "
            "straight on the Feather regulator's enable pin."),

    # ------------------------------------------------------------ the four lights
    "LED1": ("POWER light", "A green light.", "Lit whenever the 3.3 V rail is up: the instrument is switched on and has power."),
    "R58": ("POWER light's resistor", "A 470 ohm resistor.", "Sets the POWER light's current."),
    "LED2": ("LINK light", "A green light.",
             "Lit by the firmware while the screen on the computer is talking to the board."),
    "R64": ("LINK light's resistor", "A 470 ohm resistor.", "Sets the LINK light's current."),
    "LED3": ("HEAT light", "A yellow light.",
             "Lit by the board itself, with no help from the firmware, exactly while the heater supply is enabled. Its current "
             "comes from the Feather's enable pin and returns through Q4, which only the cutoff latch turns on."),
    "R65": ("HEAT light's resistor", "A 470 ohm resistor.", "Sets the HEAT light's current."),
    "Q4": ("HEAT light's switch", "A small transistor.",
           "Lets the HEAT light's current through only while the cutoff latch is set."),
    "LED4": ("FAULT light", "A red light.",
             "Lit by the firmware. Steady: a fault has turned the heater off and has not been cleared. Flashing: something is "
             "wrong that has turned nothing off, such as a sensor unplugged while the heater is off."),
    "R66": ("FAULT light's resistor", "A 470 ohm resistor.", "Sets the FAULT light's current."),

    # ------------------------------------------------------------ the step-down converter
    "U2": ("Step-down converter (TPS62933F)",
           "A switching converter: it chops the 5 V at 638 thousand times a second and, with L1, turns it into a lower voltage "
           "with little waste.",
           "Makes the 1.8 V rail the heater runs from. It runs only while the cutoff latch is set and the Feather's pin 6 is high. "
           "Its switching speed is chosen to sit between the frequencies the temperature ADC is sensitive to."),
    "L1": ("Step-down inductor", "A 4.7 uH power inductor, the large grey block.",
           "Stores energy between the converter's switching pulses; it and the output capacitors smooth them into a steady 1.8 V."),
    "C33": ("Bootstrap capacitor", "A 100 nF ceramic capacitor.", "Lets the converter drive its own upper switch."),
    "R21": ("Rail voltage setting, upper", "A 24.9 k resistor.", "With R22 it sets the heater rail to 1.80 V."),
    "R22": ("Rail voltage setting, lower", "A 20.0 k resistor.", "The lower half of that divider."),
    "C34": ("Soft-start capacitor", "A 10 nF capacitor.", "Makes the heater rail rise gently when the converter is enabled."),
    "R23": ("Switching-speed setting", "A 33.2 k resistor.", "Sets the converter's switching frequency to 638 kHz."),
    "C22": ("Rail capacitor", "A 22 uF ceramic capacitor.", "One of three that hold the 1.8 V heater rail steady."),
    "C23": ("Rail capacitor", "A 22 uF ceramic capacitor.", "One of three that hold the 1.8 V heater rail steady."),
    "C37": ("Rail capacitor", "A 22 uF ceramic capacitor.", "One of three that hold the 1.8 V heater rail steady."),

    # ------------------------------------------------------------ the heater and its current regulator
    "J5": ("HEATER terminal", "A two-way screw terminal on the top edge.",
           "The heater's two leads, either way round. One screw is the heater rail after the current monitor, the other goes "
           "down through the pass transistor to ground."),
    "C24": ("Heater terminal capacitor", "A 10 uF ceramic capacitor across the two heater screws.",
            "Keeps the current regulator stable whatever the length of the heater's leads, and keeps ripple out of them."),
    "Q2": ("Pass transistor",
           "A power transistor, held partly on. The copper area round it carries its heat away.",
           "The heater current flows down through it. The op-amp turns it just far enough that the current is exactly what was "
           "asked for, so the heater gets a steady current, not pulses. It turns between 0.3 and 0.6 W into heat."),
    "R24": ("Current-sense resistor", "A 0.1 ohm resistor, under the pass transistor.",
            "The heater current passes through it to ground. The voltage across it, 0.1 V per ampere, is what the regulator "
            "holds and what the over-current trip watches. The two grounds meet at its ground end."),
    "NT1": ("Ground link", "A short bridge of copper, drawn as a part so that the layout keeps it in one place.",
            "The only place the quiet ground meets the power ground: right at the ground end of the current-sense resistor. The "
            "current regulator therefore measures against the resistor's own ground, and none of the supply's current crosses "
            "the ground the sensors are read against."),
    "C40": ("Ground bridge for fast edges", "A 100 nF capacitor between the two grounds, beside the Feather's ground pin.",
            "Gives the fast edges of the logic signals a short way back to the Feather. It passes no steady current."),
    "R52": ("Heater low-side divider, upper", "A 30.1 k resistor.",
            "With R53 it divides the voltage at the heater's low side by four, for the Feather to measure."),
    "R53": ("Heater low-side divider, lower", "A 10 k resistor.", "The lower half of that divider."),
    "C31": ("Heater low-side filter", "A 100 nF capacitor.", "Steadies that divided voltage."),
    "U3": ("Current regulator's op-amp (TLV333)",
           "A precise amplifier with almost no offset of its own.",
           "Compares the voltage across the current-sense resistor with the level the Feather's DAC sets, and turns the pass "
           "transistor until the two agree."),
    "C26": bypass("the op-amp"),
    "R25": ("Gate resistor", "A 4.7 k resistor between the op-amp and the pass transistor's gate.",
            "Part of what keeps the current regulator from oscillating: its value was found by simulation."),
    "R26": ("Gate pull-down", "A 100 k resistor.", "Holds the pass transistor off whenever nothing is driving its gate."),
    "R27": ("Sense feedback resistor", "A 10 k resistor.",
            "Brings the current-sense voltage to the op-amp's input. With C25 it sets how fast the regulator responds."),
    "C25": ("Regulator compensation", "A 10 nF capacitor from the op-amp's output back to its input.",
            "Makes the op-amp an integrator: it moves its output steadily until the current is right, without overshooting."),
    "R28": ("Zero offset", "A 4.7 M resistor from 3.3 V.",
            "Adds a tiny bias so that any DAC output below a quarter of a volt means no current at all. The DAC cannot be relied "
            "on to reach exactly zero."),
    "R29": ("DAC pull-down", "A 100 k resistor.",
            "Holds the current setting at zero before the firmware has started the DAC, and whenever the Feather is in reset."),
    "R30": ("Current setting divider, upper", "A 34.8 k resistor.",
            "With R31 it scales the DAC's 0 to 3.3 V down to the 0 to 85 mV that the current-sense resistor produces. Full scale "
            "is therefore fixed by two resistors: the board cannot pass more than 0.85 A whatever the firmware asks."),
    "R31": ("Current setting divider, lower", "A 1 k resistor.", "The lower half of that divider."),
    "C27": ("Current setting filter", "A 100 nF capacitor.", "Smooths the current setting."),
    "Q3": ("Gate clamp", "A small transistor.",
           "When the cutoff latch trips, it shorts the pass transistor's gate to ground: the heater current stops even if the "
           "step-down converter keeps running."),

    # ------------------------------------------------------------ the cutoff latch and the enable line
    "U4": ("Cutoff latch (74LVC1G74)",
           "A one-bit memory.",
           "Remembers that something tripped. Any of the four trips clears it, and it stays cleared until the firmware sets it "
           "again, which it cannot do while a trip is still present. Its output opens the input switch and lets the step-down "
           "run; its inverted output clamps the pass transistor's gate."),
    "C29": bypass("the latch"),
    "R33": ("Fault line pull-up", "A 100 k resistor to 3.3 V.",
            "Holds the fault line high until one of the four comparators pulls it low."),
    "C28": ("Power-up hold", "A 100 nF capacitor on the fault line.",
            "Keeps the fault line low for a few milliseconds as the 3.3 V rail comes up, so that the latch starts out tripped."),
    "R32": ("Reset line pull-down", "A 100 k resistor.", "Holds the latch's reset line low while the Feather is not driving it."),
    "R55": ("Latch read-back resistor", "A 1 k resistor.",
            "The latch's state reaches the Feather through it, so that a Feather pin wrongly set as an output cannot fight the latch."),
    "R56": ("Board marker: current drive", "A 1 k resistor from the Feather's pin 11 to ground.",
            "Tells the firmware this board drives the heater with a steady current and has a cutoff latch."),
    "R57": ("Board marker: USB power", "A 1 k resistor from the Feather's pin 12 to ground.",
            "Tells the firmware this board takes the heater's power from USB."),
    "R34": ("Enable resistor", "A 22 k resistor from the latch's output to the step-down's enable pin.",
            "With R35 it turns the latch's 3.3 V into a level the enable pin accepts, and lets pin 6 pull that level down."),
    "R35": ("Enable pull-down", "A 47 k resistor.", "Holds the step-down off unless the latch is driving its enable pin high."),
    "C38": ("Enable filter", "A 10 nF capacitor at the step-down's enable pin.", "Keeps stray pickup from switching the step-down on."),
    "D3": ("Enable gate", "Two small Schottky diodes in one package.",
           "Let the Feather's pin 6 pull the step-down's enable low. The step-down therefore runs only when the latch is set and "
           "pin 6 is high, both at once."),
    "R36": ("Pin 6 pull-down", "A 2.2 k resistor.",
            "Holds pin 6's line low while the Feather is in reset or unplugged, which keeps the step-down off."),

    # ------------------------------------------------------------ the four trips
    "U5": ("Comparators: block too hot, sensor lead open (TLV9032)",
           "Two comparators in one package. Each watches the block sensor's voltage against a fixed fraction of the same reference.",
           "One trips the latch when the block passes about 38 degC. The other trips it when the sensor's lead comes off. A "
           "shorted lead reads as hot and trips the first."),
    "R54": ("Comparator input resistor", "A 10 k resistor.",
            "The comparators see the block sensor's voltage through it, which protects their inputs and keeps them from "
            "disturbing the reading the ADC takes."),
    "C36": ("Comparator input filter", "A 10 nF capacitor of the steady C0G kind.", "Filters the comparators' view of the sensor."),
    "C32": bypass("the first pair of comparators"),
    "R40": ("Over-temperature threshold, upper", "A 100 k resistor, accurate to 0.1 %.",
            "With R41 it fixes the temperature at which the board cuts the heater: about 38 degC."),
    "R41": ("Over-temperature threshold, lower", "A 6.19 k resistor, accurate to 0.1 %.",
            "The block sensor's own resistance at the trip temperature, as a fixed resistor."),
    "R42": ("Open-lead threshold, upper", "A 100 k resistor.", "With R43 it fixes the level that means the sensor's lead is open."),
    "R43": ("Open-lead threshold, lower", "A 33.2 k resistor.", "A sensor that reads more than this has come unplugged."),
    "D4": ("Trip combiner", "Two small Schottky diodes in one package.",
           "Let either of these two comparators pull the fault line low without affecting the other."),
    "U6": ("Comparators: supply fault, too much current (TLV9032)",
           "Two more comparators in one package.",
           "One trips the latch if the heater rail rises above about 2.5 V, which is what a failed step-down does. The other "
           "trips it if the heater current passes about 0.9 A."),
    "C35": bypass("the second pair of comparators"),
    "R44": ("Rail divider, upper", "A 30.1 k resistor.", "With R45 it divides the heater rail by four for the supply-fault comparator."),
    "R45": ("Rail divider, lower", "A 10 k resistor.", "The lower half of that divider."),
    "R46": ("Supply-fault threshold, upper", "A 43.2 k resistor.", "With R47 it sets the level the divided rail is compared with."),
    "R47": ("Supply-fault threshold, lower", "A 10 k resistor.", "The lower half of that divider."),
    "R48": ("Over-current filter resistor", "A 10 k resistor.",
            "With C30 it smooths the current-sense voltage for about a millisecond, so that a harmless blip does not trip the latch."),
    "C30": ("Over-current filter capacitor", "A 100 nF capacitor.", "The other half of that filter."),
    "R49": ("Over-current threshold, upper", "A 100 k resistor.", "With R50 it sets the current at which the board trips: about 0.9 A."),
    "R50": ("Over-current threshold, lower", "A 2.80 k resistor.", "The lower half of that divider."),
    "D5": ("Trip combiner", "Two small Schottky diodes in one package.",
           "Let either of these two comparators pull the fault line low without affecting the other."),

    # ------------------------------------------------------------ test pads
    "TP3": pad("VRAIL", "The 1.8 V heater rail."),
    "TP4": pad("GATE", "The pass transistor's gate."),
    "TP5": pad("SENSE", "The current-sense voltage: 0.1 V per ampere of heater current."),
    "TP6": pad("SET", "The current the firmware is asking for, as a voltage."),
    "TP7": pad("FAULT_N", "The fault line: low while any trip is present."),
    "TP8": pad("RUN", "The latch's output: 3.3 V while it is set."),
    "TP9": pad("BUCK_EN", "The step-down's enable pin."),
    "TP10": pad("GND", "The power ground, for the meter's other lead."),
    "TP11": pad("VIN", "The step-down's input: the 5 V from USB, after the fuse, the input switch and the filter."),

    # ------------------------------------------------------------ holes
    "H1": hole("top left"), "H2": hole("top right"), "H3": hole("bottom left"), "H4": hole("bottom right"),
    "H11": spare("by Ref+"), "H12": spare("by VIN"), "H13": spare("by Ref-"), "H14": spare("by RESET"),
}

NETS = {
    # ------------------------------------------------------------ power and ground
    "VUSB": ("5 V from USB", "Straight from the Feather's USB-C socket, by its USB pin. Everything the heater uses comes in here."),
    "VUSB_F": ("5 V after the fuse", "The same 5 V after the resettable fuse, at the input switch."),
    "VIN_SW": ("5 V after the input switch", "Present only while the cutoff latch is set. The first half of the input filter hangs on it."),
    "VIN_F": ("Step-down input", "The filtered 5 V the step-down converter runs from."),
    "VRAIL": ("Heater rail, 1.8 V", "The step-down converter's output: the supply the heater current is drawn from."),
    "HEAT_P": ("Heater +", "The heater rail after the current-measuring resistor, at the HEATER terminal."),
    "DRAIN": ("Heater -", "The heater's other lead, on its way down through the pass transistor. Its wide copper carries the transistor's heat."),
    "3V3": ("3.3 V", "From the Feather's own regulator. Powers the sensing network, the ADC, the op-amp, the comparators, the latch and the lights."),
    "GND": ("Quiet ground", "The ground of the sensing network, the ADC, the op-amp, the comparators and the latch. It meets the power ground at one point, NT1, and carries only a few milliamps."),
    "PGND": ("Power ground", "The ground of the heater supply, and the Feather's one ground pin. Everything taken from USB returns through it, on copper of its own along the bottom edge."),
    "SGND": ("Sensors' ground", "The return of the two temperature sensors. It meets the quiet ground at one point, NT2, so that nothing else's current flows in it."),

    # ------------------------------------------------------------ sensing
    "REFP": ("Sensor reference", "The filtered 3.3 V that powers both sensor dividers and is the ADC's reference. The ADC reads each sensor as a fraction of it."),
    "REFN": ("Reference return", "The ADC's Ref- pin, taken to the sensors' ground through 1 k."),
    "NTC0": ("Block sensor", "The voltage across the sensor in the block. Only four things touch it: the terminal, its series resistor, and the resistors to the ADC and to the cutoff's comparators."),
    "NTC1": ("Oil sensor", "The voltage across the sensor in the oil."),
    "A0": ("ADC input, block", "The block sensor's voltage after its protection resistor, at the ADC."),
    "A1": ("ADC input, oil", "The oil sensor's voltage after its protection resistor, at the ADC."),
    "A2": ("ADC input, spare", "The ADC's unused input, brought to a test pad."),
    "A3": ("Sense wire", "The sensors' ground as the ADC sees it, so that each sensor is measured against its own return."),
    "NTC0_F": ("Block sensor, for the cutoff", "The block sensor's voltage after 10 k and a small capacitor, at the cutoff's two comparators."),

    # ------------------------------------------------------------ the Feather's lines
    "SDA": ("I2C data", "The data wire shared by the ADC and the current monitor."),
    "SCL": ("I2C clock", "The clock wire shared by the ADC and the current monitor."),
    "DAC": ("Current setting, from the Feather", "The Feather's DAC output, 0 to 3.3 V: how much heater current the firmware wants."),
    "DRAIN_DIV": ("Heater - for the Feather", "The voltage at the heater's low side, divided by four, on its way to a Feather input."),
    "VIN_DIV": ("Step-down input, for the Feather", "The step-down's input voltage, divided by three, on its way to a Feather input."),
    "SW_FLT": ("Input switch's flag", "Low while the input switch is limiting the current or too hot."),
    "HEAT_EN": ("Heater supply enable", "The Feather's pin 6. High lets the step-down run, if the latch is set; it also feeds the HEAT light."),
    "LATCH_RST": ("Latch reset", "The Feather's pin 5. A rising edge sets the cutoff latch, unless a trip is still present."),
    "RUN_MCU": ("Latch state, to the Feather", "The latch's output after 1 k, at the Feather's pin 9."),
    "INA_ALERT": ("Current monitor's alert", "An output of the current monitor that the firmware does not use yet."),
    "STRAP_G": ("Board marker, pin 11", "Tied to ground through 1 k: steady current drive and a cutoff latch."),
    "STRAP_H": ("Board marker, pin 12", "Tied to ground through 1 k: powered from USB."),
    "FEN": ("Feather enable", "The enable pin of the Feather's 3.3 V regulator. The on/off switch pulls it low to turn the instrument off."),
    "SW_EN": ("On/off switch contact", "Between the switch and its 100 ohm resistor."),
    "FAULT_LED": ("FAULT light drive", "The Feather's pin A4. High lights FAULT."),
    "LINK_N": ("LINK light drive", "The Feather's pin A5. Low lights LINK."),

    # ------------------------------------------------------------ inside the lights
    "LED_A": ("POWER light, fed", "Between the POWER light and its resistor."),
    "LINK_A": ("LINK light, fed", "Between the LINK light and its resistor."),
    "HEAT_A": ("HEAT light, fed", "Between the HEAT light and its resistor."),
    "HEAT_K": ("HEAT light, return", "From the HEAT light down to the transistor that the latch turns on."),
    "FAULT_A": ("FAULT light, fed", "Between the FAULT light and its resistor."),

    # ------------------------------------------------------------ the input switch and the step-down
    "ILIM": ("Current-limit setting", "The input switch's limit pin and its setting resistor."),
    "SW": ("Switching node", "The step-down converter's output before the inductor: it jumps between 0 and 5 V 638 thousand times a second, and is kept as small as it can be."),
    "BST": ("Bootstrap", "The small supply the converter makes for its own upper switch."),
    "SS": ("Soft start", "Sets how gently the heater rail rises."),
    "FB": ("Feedback", "The divided heater rail, by which the converter holds it at 1.8 V."),
    "RT": ("Switching-speed pin", "The converter's frequency-setting pin and its resistor."),
    "BUCK_EN": ("Step-down enable", "High only when the latch is set and the Feather's pin 6 is high. It is one pin away from the converter's 5 V pin, which is why it has its own test pad."),

    # ------------------------------------------------------------ the current regulator
    "GATE": ("Pass transistor's gate", "What the op-amp drives to set the heater current. A tripped latch shorts it to ground."),
    "SENSE": ("Current sense", "The voltage across the 0.1 ohm resistor under the pass transistor: 0.1 V per ampere."),
    "OA": ("Op-amp output", "The op-amp's output, before the gate resistor."),
    "SET": ("Current setting", "The DAC's voltage scaled down to match the current-sense voltage."),
    "INN": ("Op-amp input", "Where the current-sense voltage, the small zero offset and the op-amp's own feedback meet."),

    # ------------------------------------------------------------ the latch and the trips
    "RUN": ("Latch output", "High while the cutoff latch is set. It closes the input switch, lets the step-down run and lets the HEAT light light."),
    "TRIPPED": ("Latch output, inverted", "High while the latch is tripped: it turns on the transistor that shorts the pass transistor's gate to ground."),
    "FAULT_N": ("Fault line", "Pulled low by any of the four comparators. Low clears the latch, and holds it cleared."),
    "TRIP_HOT": ("Trip: block too hot", "That comparator's output."),
    "TRIP_OPEN": ("Trip: sensor lead open", "That comparator's output."),
    "TRIP_OV": ("Trip: supply fault", "That comparator's output."),
    "TRIP_OC": ("Trip: too much current", "That comparator's output."),
    "TH_HOT": ("Over-temperature threshold", "A fixed fraction of the sensor reference: what the block sensor reads at about 38 degC."),
    "TH_OPEN": ("Open-lead threshold", "A fixed fraction of the sensor reference: more than any connected sensor reads."),
    "RAIL_DIV": ("Heater rail, divided", "A quarter of the heater rail, for the supply-fault comparator."),
    "REF_OV": ("Supply-fault threshold", "The level the divided rail is compared with."),
    "REF_OC": ("Over-current threshold", "The level the current-sense voltage is compared with: about 90 mV, 0.9 A."),
    "SENSE_F": ("Current sense, filtered", "The current-sense voltage after a millisecond's smoothing, at the over-current comparator."),
}

NEIGHBOURS = {
    "feather": ("Feather STM32F405 Express",
                "Adafruit's processor board, plugged into the two long socket strips by its own pins, USB end to the left.",
                "Runs the firmware, talks to the computer over its USB-C socket, and takes all of the instrument's power from "
                "that socket. It reads the ADC and the current monitor, sets the heater current with its DAC, and drives the "
                "LINK and FAULT lights."),
    "adc": ("ADS122C04 ADC breakout",
            "Adafruit's 24-bit ADC board, plugged into the two six-way sockets.",
            "Measures the two temperature sensors as fractions of the reference they are powered from, to well under a "
            "thousandth of a degree."),
}
