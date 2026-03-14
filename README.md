# **HotGCodeGen User Manual**

Welcome to the user manual for this 4-axis hotwire gcode generator! This was intended as a private project so you'll have to excuse me if the code is somewhat messy and not well commented.

## Requirements

### System requirements

- MacOS (Will probably work on Windows/Linux with some minor path fixes)
- Pronterface for sending the gcode to the cutter

### Packages

Note: Older versions of these packages might work too, these are just the ones I use in my environment.

- python >= 3.14
- numpy >= 2.4.2
- shapely >= 2.1.2
- matplotlib >= 3.10.8
- numpy-stl >= 3.2.0
- PyQt6 >= 6.8.1

## How to use

This program takes in two dxf files (of the root and tip section of a wing), some parameters and outputs gcode that drives the XYUV axes of a 4 axis hotwire cutter as well as heat up the hotwire to a set power level (without direct temperature control).

### Step 1: Clone the repo

### Step 2: Download the required packages

### Step 3: Run HotGcodeGen.py

### Step 4: Configure slicer

After starting the python script, a Window labeled "4-Axis Hotwire G-code Generator" should pop up (It can take a while when doing it for the first time).

On the left of the window, there is a list of parameters and on the right, there is some displayed graphics for the current cutting job.

First you will have to give the program the dxfs of the root and tip cross sections of the wing. You can do that by pressing on the fields or just dropping the files into them.

After that, you can **start setting the parameters**:

(**Note:** The x-axis is parallel to the horizontal movements of one of the toolheads, the y-axis is parallel to the vertical movements of one of the toolheads and the z-axis is in the direction of the wire connecting both toolheads)

#### **Material settings**

**Thickness (mm):**

Set the dimensions of your foam block in the z - direction in milimeters.

#### **Profile transformations**

**Front/Back origin point:**

Select a specific point in the front dxf profile that will count as the new origin. Left will pick the leftmost (minimum x coordinate) point on your profile and set that to the origin and so on...

Custom will allow you to set a custom point to the origin.
A new textbox will appear below and you will be able to insert the point as a tuple in milimeters (x-coord, y-coord).

If for example you just want the same origin point as in your CAD software, you can select custom and then insert (0,0) into the textbox.

**Front/Back X/Y Position:**

Translate the front or back profile in the x or y direction by a given number of milimeters.

**Front/Back rotation axis:**

Choose the point around which you want to rotate the profile.

Left will choose the leftmost point of the profile, center will pick the centroid of the profile and so on. You can again choose a custom rotation point as well.

**Ground part to bottom left:**

This option will move the part as far left (min x) and down (min y) as possible without exceeding the machine bounds.

#### **Computation settings**

**Number of interpolation points:**

Essentially the "resolution" whith which the program will parse the dxf. It will create a polygon with that number of vertices to represent the profile.

**Identical sections:**

Tell the program when the root and tip sections are identical. Not really necessary but skips runs a bit faster.

**Sync point detection angle:**

**Note:** Sync points are certain points along the toolpath that the program will mark. One point on the front profile will be paired to another point on the back profile. The program will then write the gcode such that both of these paired sync points will be hit at the same time. For example the trailing edge point of a wing, where both Toolheads have to arrive at at the same time to achieve a clean trailing edge.

The program will mark all corner points at a corner larger than the sync point detection angle as a sync point. This is done to filter out gradual curvature changes.

**Automatic sync point pairing:**

Prompt the program to pair the synch points automatically.

After running, you can check the pairing by looking at how the points are numbered in the graph. Two points with the same number on the front and back profile will be paired.

If disabled, you will be prompted to insert your own synch point pairs in the following format: (front_p1, back_p1),(front_p2, back_p2), ...

If doing so, it is recommended to run the program once with automatic synch point pairing such that all detected synch points are visible on the right half of the window. Then you can chose the pairs via counting the points from the marked starting point in the cutting direction.

For example: You want to pair the the starting points of both profiles as well as the trailing edges. The starting point always has the index 0, so you define the first pair as (0,0). Then you see that the trailing edge is the third point in the front profile and the second point in the back profile. That means that the point index for the trailing edge in the front profile will be 2 and in the back profile it will be 1. Hence your second pair will be (2,1). Then you insert (0,0),(2,1) into the text field below the unchecked option.

**Max feature size:**

Needed for automatic sync point pairing and must be given in milimeters. For example the max feature size for a wing with a rectangular notch in both sections will be the diagonal across the larger of the notches.

**Entering side:**

Choose from which side the hotwire should enter the material.

**Shift front/back entry point:**

Shift the entry point of each section, given in degrees. A shift by 360 degrees will put the starting point back where it was before, a shift by 180 degrees will shift the point by half the toolpath length.

**Reverse front/back profile direction:**

Change the direction along which the toolpath will be followed by the cutter.

**Show 3D plot:**

As soon as the gcode is generated, a new window will pop up with an interactable 3d model of the cut. A non interactable screenshot of the 3d plot is shown on the right side of the window by default.

**Generate stl of cut:**

Saves an stl of the cut part onto your desktop for comparing with the original 3d model.

#### **Machine settings**

**Bed thickness:**

Define the size of the maximum cutting volume in the z direction in milimeters.

**Bed width:**

Define the size of the maximum cutting volume in the x direction in milimeters.

**Bed height:**

Define the size of the maximum cutting volume in the y direction in milimeters.

**Check if cut exceeds machine bounds:**

Throws an error when the required toolhead position exceeds the cutting volume. Can be disabled to check where this happens.

**Feedrate:**

Choose how fast the toolheads move in mm/s.

**Power:**

Choose the power level of the hotwire.

**Wire thickness:**

Choose the cutting diameter of the hotwire. So hotwire diameter + diameter around which it melts the material.

### Step 5: Run slicer

After setting the parameters, you can scroll down on the left half of the window and click the Generate G-Code button to run the slicer.
After this, the gcode file will be put onto your desktop and some information about the cut will be displayed at the bottom of the left half of the window as well as on the right half.

**Bottom left half:**

In the text box on the top, some infos and warnings will be displayed.

It will show the minimum required dimensions of the foam block as well as the x-position where it has to be centered at.
The synch point pairs are mostly for debugging since they are given in the internal vertex numbering (might change this later).

In the text box below is the generated gcode.

**Right half:**

Here some visual information is displayed.

First a picture of a 3d model of the cut.

Below are two graphs showing various infos on the cut and profiles.
The blue profile is the original dxf without applied origin changes and rotations.
The orange profile shows how the cut will look like at the front/back side of the foam block.
The green profile is the actual toolpath of the front/back toolhead.

### Step 6: Send Gcode to cutter and cut

After sucessfully generating the gcode, you have to open pronterface, connect to the cutter and upload the gcode file to there.

(The only reason that pronterface is needed is because of the ;@pause command it detects in the gcode to pause the cut, this can be replaced to work with other software)

After starting the cut, the cutter should home all axes sequentially, position itself for the start of the cut and then wait.

Now you can place the foam block at the required position and continue the cut on the pronterface GUI. The wire will start to heat up and the cutter should pause for 45 seconds to wait for the temperature to become steady. Then the cutter will start cutting the piece.

After the cut, it should exit and turn the hotwire off automatically.