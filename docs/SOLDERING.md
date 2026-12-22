# Soldering the buddy

A step-by-step guide to soldering it, with tick boxes. The drawing shows every joint:

![Soldering guide](soldering.svg)

**How it's organised:**
- **Modules.** Each part becomes a small module with its leads already on it. You
  build and check one module at a time, at the table.
- **Bus bars.** Many parts need GND (or 3V3), but the XIAO has only one GND pin and
  one 3V3 pin. So all the GND leads meet on one bus bar, a short piece of bare wire,
  and a single wire goes from the bar to the XIAO. Same for 3V3.
- **XIAO end.** Every wire ends in a female Dupont plug that pushes onto the XIAO's
  header pins. There's no soldering on the XIAO itself.

## The header pins: keep them

Don't unsolder them. Desoldering 14 pins next to the camera connector is the easiest
way to lift a pad and ruin the board. With plugs, how the headers sit doesn't matter:
each plug only has to fit onto its own pin.

**Plugs:** cut the male-to-female jumpers in half. Each female half is a plug
with a wire tail, and that tail is what you solder to your part.

Only if the dry fit shows there's no room for plugs (header plus plug needs about
2 cm behind the board) would you trim the pins and solder wires straight onto them.
Decide that during the dry fit, not now.

## Before you start

- [ ] Board unplugged, everything off the breadboard.
- [ ] Iron hot (about 330 °C), damp sponge or brass wool, solder, flush cutters, wire
  strippers, **heat-shrink** (2–4 mm), tape and a pen for labels, multimeter.
- [ ] **Dry fit first** ([ASSEMBLY.md](ASSEMBLY.md) step 2). Tape the parts where they
  will sit in the head and measure each one's distance to the XIAO, plus 3 cm. The plug
  end can't be trimmed later, so the lengths are set here.
- [ ] Cut the plug wires (female halves) to those lengths: 13 for the XIAO pins, plus
  the short leads from parts to the bus bars.
- [ ] Optional but helpful: use red for 3V3, black for GND, and one other colour for
  5V, if your jumper colours allow it.

**Every joint, the same way:**
1. Slide the heat-shrink onto the wire first.
2. Tin both sides.
3. Hold them together and touch with the iron for 2 seconds.
4. Let it cool, then tug it gently.
5. Slide the heat-shrink over the joint and shrink it.

## Step 1: build the modules

Build one module, tick it off, then do the next. "Lead" means a wire tail that will
end in a plug or on a bus bar. Label each lead with tape as soon as it's on.

### OLED screen (4 leads)

| ☐ | Pin on the board | Lead goes to | Label |
|---|---|---|---|
| ☐ | GND | GND bus | `GND` |
| ☐ | VCC | 3V3 bus | `3V3` |
| ☐ | SCL | XIAO D5 | `D5` |
| ☐ | SDA | XIAO D4 | `D4` |

Read the pin names printed on **your** board. Some put VCC first.

### Button (2 leads)

| ☐ | Leg | Lead goes to | Label |
|---|---|---|---|
| ☐ | one corner leg | XIAO D1 | `D1` |
| ☐ | the **diagonally opposite** leg | GND bus | `GND` |

### Knob (3 leads)

| ☐ | Leg (shaft facing you, legs down) | Lead goes to | Label |
|---|---|---|---|
| ☐ | left | 3V3 bus | `3V3` |
| ☐ | middle | XIAO D2 | `D2` |
| ☐ | right | GND bus | `GND` |

### Buzzer module (3 leads, built in the air)

| ☐ | Joint | Notes |
|---|---|---|
| ☐ | 100 Ω onto buzzer **+** | the 100 Ω's free end gets the lead `5V` |
| ☐ | buzzer **−** onto PN2222 **C** (right leg) | flat face to you, legs down: E · B · C |
| ☐ | 1 kΩ onto PN2222 **B** (middle leg) | the 1 kΩ's free end gets the lead `D0` |
| ☐ | lead onto PN2222 **E** (left leg) | label it `GND` |
| ☐ | 1N4007 across the buzzer's two legs | **stripe on the + side** |

Heat-shrink every joint, so no bare leg can touch another.

### RGB LED module (4 leads)

| ☐ | Leg | Joint | Lead goes to | Label |
|---|---|---|---|---|
| ☐ | red | 220 Ω onto the leg | XIAO D9 | `D9` |
| ☐ | long leg | lead straight on | GND bus | `GND` |
| ☐ | green | 100 Ω onto the leg | XIAO D10 | `D10` |
| ☐ | blue | 100 Ω onto the leg | XIAO D7 | `D7` |

Use the leg order you found with the breadboard test, and mark the red leg before
you cut anything.

### Light module (3 leads)

| ☐ | Joint | Lead goes to | Label |
|---|---|---|---|
| ☐ | photoresistor leg A | 3V3 bus | `3V3` |
| ☐ | photoresistor leg B **+** one end of the **100 kΩ** (brown, black, yellow), twisted together | XIAO D8 | `D8` |
| ☐ | the 100 kΩ's other end | GND bus | `GND` |

### Head-pat pad (1 lead)

| ☐ | Joint | Lead goes to | Label |
|---|---|---|---|
| ☐ | strip 1 cm, lay it flat on the foil, tape over it | XIAO D3 | `D3` |

No solder: it won't stick to aluminium foil.

## Step 2: check each module on its own

Before anything is joined, use a multimeter on the beep (continuity) setting.

| ☐ | Probe here | And here | Should |
|---|---|---|---|
| ☐ | button `D1` lead | button `GND` lead | beep **only while pressed** |
| ☐ | knob `3V3` lead | knob `GND` lead | **not** beep |
| ☐ | buzzer `5V` lead | buzzer `GND` lead | **not** beep |
| ☐ | buzzer `D0` lead | buzzer `5V` lead | **not** beep |
| ☐ | every bare joint | its neighbours | covered, nothing touching |

## Step 3: the two bus bars

**GND bus.** Strip 5 cm of a solid-core wire (or use a long resistor leg offcut).
Solder these 6 leads along it, about 7 mm apart, plus one lead out to the XIAO:

| ☐ | Lead on the GND bus |
|---|---|
| ☐ | OLED `GND` |
| ☐ | knob `GND` |
| ☐ | button `GND` |
| ☐ | buzzer `GND` (the PN2222 emitter) |
| ☐ | RGB `GND` (the long leg) |
| ☐ | light `GND` (the 100 kΩ) |
| ☐ | **out:** one plug lead labelled `XIAO GND` |

**3V3 bus.** Same method, with 3 leads in and one out:

| ☐ | Lead on the 3V3 bus |
|---|---|
| ☐ | OLED `3V3` (VCC) |
| ☐ | knob `3V3` |
| ☐ | light `3V3` |
| ☐ | **out:** one plug lead labelled `XIAO 3V3` |

Wrap each bar in Kapton or electrical tape, and keep the two bars apart.

## Step 4: check before power

| ☐ | Probe here | And here | Should |
|---|---|---|---|
| ☐ | `XIAO GND` plug | `XIAO 3V3` plug | **not** beep: a beep means a short, so find it |
| ☐ | `XIAO GND` plug | `5V` plug | **not** beep |
| ☐ | `XIAO 3V3` plug | `5V` plug | **not** beep |
| ☐ | `XIAO GND` plug | OLED GND pin | beep |
| ☐ | `XIAO 3V3` plug | OLED VCC pin | beep |

## Step 5: plug onto the XIAO

With the USB cable unplugged, push each plug onto its pin. Top view, USB at the top:

| ☐ | Left side, top to bottom | Plug | | ☐ | Right side, top to bottom | Plug |
|---|---|---|---|---|---|---|
| ☐ | D0 | `D0` (buzzer) | | ☐ | 5V | `5V` (buzzer) |
| ☐ | D1 | `D1` (button) | | ☐ | GND | `XIAO GND` (GND bus) |
| ☐ | D2 | `D2` (knob) | | ☐ | 3V3 | `XIAO 3V3` (3V3 bus) |
| ☐ | D3 | `D3` (foil) | | ☐ | D10 | `D10` (RGB green) |
| ☐ | D4 | `D4` (OLED SDA) | | ☐ | D9 | `D9` (RGB red) |
| ☐ | D5 | `D5` (OLED SCL) | | ☐ | D8 | `D8` (light) |
| ☐ | D6 | nothing | | ☐ | D7 | `D7` (RGB blue) |

13 plugs in total. Count them.

## Step 6: power on and test, still on the desk

Plug in the USB and open http://buddy.local.

| ☐ | Test | Expect |
|---|---|---|
| ☐ | power on | a chirp, eyes open, the LED starts cycling |
| ☐ | turn the knob | the minutes card changes |
| ☐ | press the button | starts focus; holding it for a second cancels |
| ☐ | pat the foil | love eyes, hearts, a blip |
| ☐ | cover the light sensor | its percentage drops on the dashboard |
| ☐ | wave at the camera | "last movement" updates |

Something dead? Unplug, find its module in the drawing, and check that module's
leads and joints.

## Then

Mount everything in your figure and close it up ([ASSEMBLY.md](ASSEMBLY.md) step 5),
then tune in place (step 6).
