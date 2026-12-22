# Building the buddy into a case

How to turn the breadboard into a finished desk buddy. It can live in anything hollow that you
can cut holes in: a 3D-printed case, a small box, a tin, a wooden cube, an old toy, a figure you like.
Everything fits in a cube of about 5 cm a side inside, and the measurements here are for that
size. With more room it only gets easier. This guide calls the front the face and the whole thing the case.

**Breadboard first, solder once.** Decide the final parts now, try them on the
breadboard with the firmware, then build one wiring harness. Fixing a joint inside a
5 cm case is miserable; adding a part on a breadboard takes five minutes.

## What goes in

| Part | What to get | Why |
|---|---|---|
| Board | Seeed XIAO ESP32-S3 **Sense** (it comes with the camera and the mic) | the base |
| Screen | 0.91" OLED, 128×32, I2C, SSD1306, address 0x3C | the eyes |
| Button and knob | a 4-leg push button; a 10 kΩ linear potentiometer (5 to 100 kΩ works too) | the base |
| Sound | passive buzzer, PN2222, 1 kΩ, 100 Ω, 1N4007 | A chime when focus or a break ends, plus chirps for pets, claps and "hi!" |
| Touch pad | a square of kitchen foil and one wire | Pat its head to pet it: a touch pad inside the top, sensed through the case (plastic, wood or card, not metal) |
| Light | common-cathode RGB LED, 220 Ω, 2 × 100 Ω | A light you can see from across the room, and while the eyes are napping: red for focus, green for a break, a fade as the timer runs out, a blink when Claude needs you, a mood colour. One hole, any colour, and the firmware can fade it |
| Light sensor | photoresistor and 100 kΩ | Reliable lights on/off, and later auto-brightness for the LED and screen. The camera adjusts its own exposure, so it reads every room as mid-grey and can't tell how bright it is |

Also a breadboard, jumper wires and a USB-C cable that carries data, not only power. The small parts
are in most electronics starter kits.

Left out, on purpose:

- **The LiPo.** It stays on USB. A battery that is always charging, next to a warm
  camera, inside a closed case is all risk and no benefit.
- **The thermistor.** The ESP32-S3 has a temperature sensor built in; the firmware
  can log it.
- **The active buzzer** (one harsh note), the 4N35 and the capacitors.
- **The 74HC595**, for now. It drives 8 LEDs from 3 pins, but every clean pin is taken
  once the RGB LED is in. If you want a row of lights later, it can replace the
  photoresistor.

## Wiring

![Wiring diagram](wiring.svg)

| XIAO pin | Goes to | Status |
|---|---|---|
| D0 · GPIO1 | 1 kΩ → PN2222 base (buzzer) | add-on |
| D1 · GPIO2 | button, other leg to GND | base |
| D2 · GPIO3 | pot middle leg | base |
| D3 · GPIO4 | foil touch pad | add-on |
| D4 · GPIO5 | OLED SDA | base |
| D5 · GPIO6 | OLED SCL | base |
| D7 · GPIO44 | 100 Ω → RGB blue leg | add-on |
| D8 · GPIO7 | photoresistor / 100 kΩ junction | add-on |
| D9 · GPIO8 | 220 Ω → RGB red leg | add-on |
| D10 · GPIO9 | 100 Ω → RGB green leg | add-on |
| 5V | 100 Ω → buzzer + | add-on |
| 3V3 | splice: OLED VCC, pot, photoresistor | base, plus LDR |
| GND | splice: OLED, pot, button, PN2222 emitter, 100 kΩ, RGB long leg | base, plus add-ons |

That leaves D6 free. It carries the boot log, so it suits an input, not a light.

## 1. Breadboard (about an hour)

1. **Buzzer driver** as in the diagram. Use the passive buzzer, the one with the
   green board showing underneath, not the sealed one with the sticker. PN2222 with
   the flat face toward you and legs down is E · B · C, but check the print. The
   diode's stripe goes toward 5V.
2. **Touch pad:** tape a 3 × 3 cm square of foil to anything plastic and run a wire
   from D3 to it. Solder doesn't stick to aluminium, so tape the stripped end flat onto
   the foil.
3. **RGB LED:** longest leg to GND; red through 220 Ω to D9, green through 100 Ω to D10,
   blue through 100 Ω to D7. That's for common cathode. If the colours come out
   inverted, yours is common anode: long leg to 3V3 instead, set `LED_COMMON_ANODE` to 1
   in `led.h` and flash again.
   Prefer two separate LEDs? Red on D9 and green on D10, same resistors, long leg to the
   resistor, short leg to GND.
4. **Photoresistor:** between 3V3 and D8, with 100 kΩ (brown, black, yellow) from D8 to GND.
   10 kΩ works but squeezes a lit room into under 10%; with 100 kΩ, ceiling light
   reads about 90% and only a monitor about 25%.
5. Flash the firmware (see [`BUDDY.md`](BUDDY.md)), then check each part.

## 2. Dry-fit the case (no solder yet)

**Look inside first.** Open the case and measure the space before planning anything: walls, ribs and
screw posts take some of it. A cube with 46 mm inside has held all of it. Tighter than that, leave
out some of the add-ons, or let the light and the buzzer sit somewhere else, like a base or a body.

**Keep one way in.** Make one side, best the back, a service door: held shut with a screw, a magnet,
tape or a dab of Blu-Tack. Fix every other part that moves, since wires and hinges don't mix.

**Metal** blocks WiFi and the touch pad. In a tin, put the antenna and the pad behind a part that isn't metal, and keep
bare joints off the walls.

**The camera and the screen go on the same face.** The
buddy needs to look at you.

| Where | What | Hole |
|---|---|---|
| Face, eye line | OLED behind one window across the middle of the eye line | 24 × 8 mm window. The glass is 26 × 11.4 mm, the board 38 × 12 mm |
| Face, forehead | camera lens, centred above the screen; the XIAO stands upright behind it | Ø 8.5 mm, fits its barrel |
| Right side | knob, with the button next to it (thumb side) | Ø 7.5 mm for the shaft; about 6 mm for the button's plunger or cap |
| Top, inside | foil touch pad, taped to the inner wall | none |
| Top or face | photoresistor, its head just behind or through the hole, facing the room light | Ø 5 mm |
| Back, low | USB-C cable out | about 13 × 8 mm slot for the plug |
| Top-back, bottom | air: the camera runs warm | 4 to 6 × Ø 3 mm |
| Back or bottom | buzzer behind a few small holes | 3 to 5 × Ø 2 mm |
| Face below the screen, or a side | RGB LED, poking through or glowing behind | Ø 5 mm. |
| Inside wall | the flat WiFi antenna, taped flat, away from the OLED | none |

**The screen is its eyes**, and small: the lit area is 2.2 × 0.6 cm. If your case already has a face,
put the window where its eyes are and cover what's left of them, so it doesn't have four.
A strip of coloured lighting gel or cellophane over the window gives a white OLED's eyes that colour.

**Get a right-angle (90°) USB-C cable.** With the XIAO standing upright behind the
forehead, its socket points up, down or sideways. A straight plug needs about 3 cm of space
beyond the socket; an angled one turns the cable straight out the back.

Tape the parts in place with masking tape or Blu-Tack and mark every hole with a
pen. Check the lens can see out, and that the case closes. **Then measure the wire
lengths** from each part to its XIAO pin and add 2 cm.

**Cutting:** drill small pilot holes and widen them with a knife or file. For the
window, drill the four corners, cut between them, and file to the line. The Dremel works
too, at low speed: fast, it melts plastic instead of cutting it. **Don't melt
holes with the soldering iron**: some plastic, above all in toys, is PVC, which gives off toxic fumes
when melted.

## 3. Solder the harness

**How it plugs in:** if your XIAO has header pins, cut the male-to-female jumpers
in half. Each half is a female plug with a wire tail: solder the tail to the part and
plug it onto the XIAO. The board stays removable, and updates go over WiFi anyway.
Header plus plug takes about 20 mm behind the board. If the dry fit has no room for
that, cut the plug housings off and solder straight onto the header pins.

1. Tin every wire end, leg and pin before joining anything.
2. **OLED:** 4 leads. If the face comes off, leave a service loop (a bit of extra wire)
   so opening it can't rip a pad off.
3. **Button:** 2 leads on **diagonally opposite legs**. On these 4-leg switches, legs
   on the same side can be joined inside the switch; the diagonal pair always switches.
4. **Pot:** 3 leads, middle leg to D2.
5. **Buzzer driver, built in the air:** 1 kΩ onto the base leg, collector to buzzer −,
   100 Ω onto buzzer +, diode across the buzzer pins (stripe to +). Heat-shrink every
   joint. Three leads leave it: D0 (the 1 kΩ), 5V (the 100 Ω) and GND (the emitter).
6. **Touch pad:** one lead from D3, taped flat onto the foil.
7. **RGB LED:** solder each resistor straight onto its leg (220 Ω on red), heat-shrink
   each one, then 4 leads: D9, D10, D7 and the long leg to the GND splice.
8. **Photoresistor:** leads to the 3V3 splice and D8, with 100 kΩ from D8 to
   the GND splice.
9. **Splices:** GND has 6 or 7 wires in and one out to the XIAO; 3V3 has 2 or 3 in and
   one out. Twist, solder, heat-shrink.
10. Label every plug with a strip of tape (D0, D1, ... GND).
11. **With a multimeter, before power:** no continuity between 5V and GND, or between
    3V3 and GND. A beep there means a short.

## 4. Bench test, outside the case

Plug everything onto the XIAO and power it on the desk. Go through every part: eyes,
knob, button, chime, head pat, every colour of the light, light sensor, camera, WiFi. Then let it run 30 minutes
and check the temperature in the status line. Fix anything now; there's no service
access once it's glued.

## 5. Mount and close

1. OLED behind its window: hot glue on the board edges, never on the glass.
2. XIAO stack with the lens centred in its hole, hot glue on the board edges.
3. Knob and button into the side holes; a dab of hot glue on each body.
4. Foil pad on the inside of the top, buzzer behind its holes, antenna flat on a wall.
   RGB LED into its hole from inside, held with hot glue. A kit's LED is usually clear, so a
   blob of glue over its tip (or a light sanding) blends the three colours into one.
5. USB cable in, with **strain relief**: a cable tie or a blob of hot glue inside the
   case, so a tug on the cable can't pull on the socket.
6. Close it up.

## 6. Tune in place

- The camera now sits differently. Wave on your left: if the eyes look away, flip
  `CAM_MIRROR_X`; for up and down use `CAM_FLIP_Y`. The firmware expects
  the board upside down; if yours is the right way up, set `CAM_ROTATE_180` to 0 in `config.h`.
- Lights off and on, a double clap, a head pat: adjust `DARK_LEVEL`, the clap levels
  and the touch threshold from the `[status]` lines.

## Tools

Soldering iron with a fine tip, 0.6 to 0.8 mm rosin-core solder, flush cutters, wire
strippers, **heat-shrink tubing in 2 to 4 mm (rarely in a starter kit)**, a hot glue gun, a
hobby knife, a hand drill or pin vise (2, 3, 5, 7 mm bits) or the Dremel, small files, a multimeter,
masking tape and a marker. Nice to have: Kapton tape to insulate the back of the board,
thin 26 to 28 AWG silicone wire (neater than jumpers), and coloured gel for the
eyes.

Solder somewhere ventilated, cut away from your fingers, and let hot glue cool before
you touch it.
