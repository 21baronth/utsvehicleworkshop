Baron's Vehicle Workshop - Under the Sand Edition   |   0.31.0   |   Windows   |   Experimental

Built by 21baronth with assistance from OpenAI Codex (GPT-6).

## Side doors

Open Frame and choose a preset under Side doors, or set each position yourself.
Choose 1 · Front right for a single working door on that side. The seat entry,
exit and landing point follow that door. Check the driver position in Sockets.

Functional lets the player open and detach the door. Fixed keeps the closed
panel as bodywork. Removed omits the panel. If it is still part of an imported
body, separate it in Object Manager or cut it in Fit first. Switch a door back
to Functional to edit its hinge. Check Full build before exporting.

For illustrated examples, see manual pages 135-138 and guide pages 166-171.

## Quick guide

Click Quick guide below the preview or press F1. Leave the guide open while
you work, or press Esc in the guide to close it. Select a cover to open the
Product manual for reference or the Sierra guide for a step-by-step build.

The offline edition includes both PDFs. The standard download opens them
on the Workshop site. To use it offline, save the two PDFs in the docs
folder beside the covers, keeping the original filenames.

Product manual (PDF)
https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Product-Manual-0.31.0.pdf?rev=48d65152236a

Illustrated Sierra guide (PDF)
https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Guide-0.31.0.pdf?rev=39e29a0102cb

## Automatic Vehicle Book registration

Vehicle Book download
https://github.com/21baronth/uttaf/releases/tag/vehicle-book-v0.4.0

Every export includes a Vehicle Book v1 listing.
In Build, optionally set the display name, author, version and preferred
spawn distance (950–2000 cm). A blank name uses the dashboard name, then
the vehicle ID. Clear Allow Add to Discovered for a spawn-only listing.
These details are public in the PAK. Leave author blank for no credit.
Keep the permanent vehicle ID when updating the same car.

Choose UTTAF + Vehicle Book for a portable car. Build with the original
game PAK. The player needs UTTAF 2.17.1 with the Vehicle Book 0.4.0 module.
Road Rituals 1.0.1 is optional. No per-car Ctrl shortcut or shared override
is needed. Close the game, back up the save and replace any earlier PAK for
this ID. Restart and press N on foot to browse and spawn.

Clean game and Installed mods keep the Ctrl shortcut. Use Installed mods to
merge existing patches. Rebuild those exports after changing shared mods.

## Close gaps with Panel Builder

Finish the moving parts and trunk lining first. Open Panel Builder under
Workshops, then hide moving parts to reach a gap. Trace the rim in order or
use Find openings, click a blue edge, Frame it and review before Fill selected.
Leave windows, access openings and wheel arches open. For Bridge edges, mark
the two ends of each edge in the same direction. Drag points or enter XYZ in cm.
Attach a fixed liner to Body. Attach a lid backing to Trunk / tailgate.
Leave Collision off for visual repairs. Check the full swing in Move and
inspect collision before export. Replacing the body clears its panel set.

## Check the cabin before placing sockets

After assembly, turn off Show item preview. Look for a built-in steering
wheel, shifter or handbrake. If the game will supply a working copy,
open Object Manager and use Pick connected piece to select the imported
one. Ctrl-click additional pieces. Use Isolate to check that the column,
dashboard and console are clear. Choose Show all, Exclude from export,
Assign and Apply objects. Hide only changes the preview.

See the manual on pages 106-108 and the illustrated guide on pages 136-138.
For trunk lining and the two save tests, see manual pages 103-105 and
guide pages 132-135.

## Check the fit and arrange holders

In Sockets, choose Inspect fit to review mounting points. Check the driver
pose and access zones before exporting. Use Holder Manager to set up to
10 mounts on the body, separate doors or hatch. Arrange all replaces the
current layout. Use Straighten all to level existing mounts without moving
them. Check panel travel and clearance with the holders in place.

For Vehicle Book, see manual pages 127-134 or follow the Sierra export,
installation and reload test on guide pages 158-165.

See manual pages 109-118 and Sierra guide pages 139-149 for Game preview,
Holder Manager, fit inspection and clearance fixes. Use a separate copy of
the build record on guide page 172 to log test results.

For Panel Builder, see manual pages 119-126. Follow Sierra guide pages
150-157 to add two fixed bed liners and a moving tailgate backing.

## Tune a vehicle

In Tune, select a handling profile to preview its percentages. Apply profile
changes springs, front and rear damping, travel, braking, steering, torque
and gear speeds in one edit. Wheel placement, tire fit, drivetrain and mass
stay as set. Undo edit restores your previous values. Stock handling resets
the seven percentages to 100 and links rear damping to the front.

Treat the profiles as starting points. Check Live tire clearance at full
lock and compression, then test with and without cargo on a backup save.

## Cut a folded panel

Choose Fit, select a panel and click Trace. New outlines use Whole panel
automatically. Right-drag to orbit. Click on the surface along the entire
rim, including both sides of a bend. For a trunk lid, mark the top and
the vertical face between the lamps. The teal preview shows what moves.
Use Include face or Exclude face to correct individual triangles. Click
Apply cut and check the opening in Move.

Existing cuts keep their saved depth. To upgrade a flat trace, turn on
Whole panel, then drag the corners onto the actual surfaces or retrace.
Turn it off to set the inward reach from the hinge or exterior by hand.

Rebuild the PAK to save a custom trunk lid's open or closed position.
Open or close it in the game, wait for the motion to finish, then save.
Move sliders only preview the movement. Stock lids, other panels and
older saves without a recorded opening keep the game's normal behavior.

## Preview a mounted item

In Sockets, turn on Show item preview to see a teal guide at the selected
point. Frame item centers the pivot and adjusts the zoom for small details.
Drag an axis to move the point. Orbit to check the fit from a second angle.
The preview follows your edits and stays out of the project and exported PAK.

The guide uses a simplified panel, the chosen fuel cap or a representative
stock item. The driver is an estimate of the seated pose. Dimensions show
the approximate X, Y and Z spans in cm. Changing the preview engine only
changes the guide. Always check the actual equipment in game.

## Fit the cabin

In Sockets, choose Driver and use Fit driver, wheel and cassette to update only
those three points. Start here when upgrading a project with displaced cabin
parts. The seat estimate looks for a cushion and backrest under the roof.
Inspect the result with Orbit point. If the seat is missing or hard to detect,
position Driver manually and use Auto-place this point on Steering wheel.

Cabin XYZ values include the roof adjustment. Moving the driver moves the
first-person camera, with a height limit under a detected roof. The steering
estimate uses the stock seated animation and standard wheel. Moving Radio in
Edit interior carries the cassette with it. Auto-place Cassette restores its
factory offset from the radio. Review the fit with other wheel types.

## Import and collision

Importing a body starts a fresh Surface profile. Automatic boxes follow the
imported body and fitted panels, including traced panels and explicitly added
stock parts. Unassigned template meshes do not contribute collision. If a
panel needs its own collision, assign or fit it first. Importing a single
component refreshes that component and leaves unrelated edits in place.
Collision > Rebuild collision from model also works on saved projects.
Review previous shapes reopens earlier Collision Workshop overrides. Undo
restores the previous edit, including manual body boxes.

View inverted mirrors the exterior camera horizontally, including the
overlays and selection tools. It has no effect on the exported vehicle.

## Rear engine covers

In Fit, select Hood and check Rear engine cover (top hinge). Use Suggest
cut or Trace to draw the outline between the rear lights. Start with 6 cm
of inward reach. The teal faces move with the cover. In Move, raise the
Hood slider and check that the lamps and bumper stay fixed. Use Reset panel
to change the surface of a saved cut. The hatch slot stays available.
The cover moves the hood hinge. Place the engine, battery and radiator
separately if you are building a rear-engine vehicle.

## Material Manager

Import a GLB, binary FBX or OBJ. For OBJ keep the MTL and its diffuse maps
next to the model. Linked images can also be in a neighboring color ZIP.
A model ZIP may include images and one nested texture ZIP. Use Material
Manager to add missing MTL, PNG, JPEG or ZIP files. Keep imported files
under 64 MiB and 32 megapixels of decoded maps per part.

For .blend, install Blender locally or set UTS_BLENDER to its executable.
Open a trusted scene with visible meshes and packed images. Windows runs
Blender in the background with automatic scripts disabled and keeps the
converted GLB in the Imported cache. Keep that cache for saved projects.
For web use Blender's GLB export.

Select an imported part and open Material Manager. Pick a source material,
an object or a single face. Shift-click to toggle more. Drag to orbit,
right-drag to pan and scroll to zoom. Choose a map, a game material or
a region color and select Assign to selection. Apply materials commits the
draft. Undo and redo include the whole edit. Inherit removes the override
on that level. Face overrides take priority over objects, then materials.
Enable Body, Interior or Trim to replace automatic maps on matching regions.
Names and explicit Object Manager roles guide the initial region assignment.
Use explicit face or object assignments where names are ambiguous.
Lighting materials belong on the body. The game windshield keeps its
damage shader. A shared UV texture overrides automatic map choices.

The inspector links UV and winding warnings to source faces. Repeating
UVs and single-point palette samples are often intentional. Inspect these
before changing your model. Reversed normals are estimated from shared
edge direction and signed volume on closed shells. Preview textures use
the source UVs. Export packs diffuse RGB into the game's 2048 × 2048 DXT1
texture with mipmaps. Alpha, normal maps, roughness and animated materials
are outside this workflow. Use Glass for transparent windows.

## Trunk lining

Use Add trunk lining after fitting your wheels and panels. Choose Floor and walls,
Floor only or Walls only. Auto leaves drop-down tailgates open. Include the
vertical part between the taillights in the moving hatch cut. The fixed rear
wall leaves clearance for those faces in every mode. Select Rear opening and
clear Show closed lid to inspect the opening. Choose Open for no rear wall.
Fit to body and closed lids adjusts the floor, rim and sides. Clear rear wheel
wells uses the rear tire size and compression limit. Side shows that limit
in gold and fitted lids in orange. Refit to rear body keeps the selected options.
For an imported body, use Surface collision to support loose cargo. Automatic
collision follows the selected floor and walls. Stock collision stays unchanged.
Review the opening in Move and recheck any custom body in Collision Workshop.

Reuse existing floor when detected keeps a continuous deck and fills gaps
in flat collision coverage. Clear it to set a separate raised floor. Walls only
leaves the original floor collision alone.

Under Test cargo, select the main bed or a separately assigned bedbox. Enter
length, width and height in cm and an X Y offset from the compartment center.
Positive X moves forward and positive Y moves right. Preview to see the load
outline and the lowest lid clearance in Side view. Swap length and height to
check a different orientation. Red highlights risks, including gaps under 1 cm.
The test uses a rectangular load and samples lid travel every 2 degrees or less.
Verify mesh estimates in game, especially with stock or custom collision.
Test dimensions are saved with the lining. No test object is added to the PAK.

## Wheel arches

Auto Assemble uses matching arches when wheel groups are missing or uneven.
In Frame, use Fit wheel arches on a fitted body to keep your panel work.
Disable Estimate track and height if you have already tuned those values.
Inspect the tire guides in Side view. Tune > Axle shift X moves both axles
together. Positive values move them toward the nose. Undo assembly reverts.
Stock wheel size is measured from the tire meshes in the original game PAK.
With estimates enabled, the fitter adjusts the vehicle's tire scale and
compression limit. It does not change the shared tire items. Under Tune,
Restore stock tire size and limit clears both overrides.

Enable Live tire clearance in Frame or Tune. Drag Steering and move the
suspension slider below zero to inspect droop or above zero for compression.
Use Left and Right for both steering locks at full compression. Red marks
indicate possible contact with the fixed body. The preview uses the largest
stock tire dimensions, a cylinder and an estimated resting height. It excludes
moving panels and cannot read tires installed in a save. Check the fit in game.

## Suspension tuning

In Tune, clear Link rear damping to set a separate rear percentage. Linking
again uses Front damping for all four wheels. Choose Extra damping for
stock springs and 135% damping or Firm springs for 120% springs and 80%
damping. Stock resets springs and dampers to 100%. All three presets link
the axles. They preserve wheel travel, axle positions and tire dimensions.
Use Undo to recover custom settings after trying a preset.

Both presets are optional. Firm springs reduced lift on the test sedan but increased
tread overlap on ramp entry. Compare your vehicle empty and loaded on the
same route. The live preview checks geometry and cannot predict traction.

The editor stores the upper hub limit when you fit an arch. Increasing wheel
travel no longer raises that ceiling. Refit after changing the wheel mounts,
shell or steering range. Older fitted projects use their current limit until
you fit again.

## Version 0.25.0
Choose a vehicle base to fit a stock shell or keep your imported body. All bases use the Hamster runtime. After changing the frame, review the new Surface collision and any previous custom edits in Collision.
Use Move to include or omit a hood or hatch. Refit hinge to open upward corrects an inverted trunk lid and previews the opening. Drop-down tailgate uses the bottom hinge.
Use Previous and Next in Sockets to check each mount. Cabin points open the seat view. Select Orbit point or right-drag from Cabin view to inspect a mount in 3D. Drag to orbit, Shift-drag to pan and scroll to zoom. Drag an axis or right-drag the marker to move it. Recenter on point follows the edited position. Use Exterior view to return to the whole vehicle.
The driver, steering wheel and cassette mounts hide separate side doors in every camera view. Switching to an exterior mount or leaving Sockets restores the doors. To hide a door built into the body mesh, separate it first in Object Manager or Fit.
Auto-place estimates positions for one point or all enabled points.
In Sockets, uncheck accessories under Optional points or choose Omit all holders. This removes their markers, skips them in guided and automatic placement and excludes their mounting points from the exported PAK. Your project keeps the positions for later. Restore individual points by checking them again. Geometry modeled into the body stays visible.
Select Engine, Battery or Radiator in Edit engine bay. Use R to switch Move and Rotate. Arrows and Page Up/Down follow the axis hints. Shift multiplies the step by ten. Home reverts the selected part. Ctrl+Z and Ctrl+Y undo and redo inside the editor. Apply commits the edits.

## Version 0.24.0
In Object Manager, assign a separate lid to Bedbox lid. The lid uses its own attachment and opens towards the cab. Assign the tailgate to Hatch / tailgate. In Move, choose Drop-down tailgate and Rear-hinged back doors. Set Side doors to both pairs to use four doors. Verify pivots after switching modes. Spawn a new vehicle to create the extra attachment.

In Sockets, select socFuelCap and choose the Hamster round cap or the Pickup hinged fuel door. The marker locates the center of the opening on the left side. The editor shows the closed part, and the original game controls it after export. The Sierra model includes the Pickup filler recess. Other custom bodies need a matching opening and filler neck. Existing projects keep the Hamster cap unless you change the donor.

## Version 0.23.0 — Engine bay

Use Refit bay after changing the body. With Adaptive bay, Inner fenders and Wheel housings enabled, the floor follows the underbody and wheel wells. Adaptive fitting can trim donor or custom bay faces. Disable Generated floor to keep only your model's existing floor and the other selected trim.

In Edit engine bay, Adaptive bay adds inner fenders, wheel housings,
a firewall, a radiator frame and a hood seal in all three modes. Use
the tire radius, width and safety margin in cm to match the tires.
The steering and travel estimate uses the Hamster base and Tune settings.
The clearance report covers visible preview components. Red points flag
possible intersections with the body, hood, compartment and tire sweep.
Review both views before applying. These are visual meshes, so check
collision separately. Reopen older projects to review the updated adaptive fit before exporting.

## Version 0.22.0 — Cargo trim

Add trunk lining fits the rim to the body. Floor only omits the walls
and retains clearance around the rear tires. Review the result
with the hatch raised in Move. Seal cut edges extends the lower jamb
toward the rim. Back exposed cut faces adds inside surfaces along cuts
without duplicating the entire body or glass. These visual options default
to on, including on existing projects. Turn them off to keep older geometry.
For a model with separate objects, only traced cuts receive jambs. Verify
clearance and edit collision separately in Collision Workshop.

## Version 0.21.0 — Panel checks

Move automatically backs thin imported and cut panels by 1.5 cm, including
older cuts with zero thickness. Turn off Auto-back to retain bare skins.
Manual positive lining thickness takes priority. Check body clearance in
Move, then step through crossings or play the cycle. Gold rings show possible
contact and red marks the current angle. Review stock panel warnings in
Full build. Review trunk lining and apply it only if the cargo floor is open.
Checks use samples and can miss small details. Check collision separately.

## Version 0.20.0 — Workspace

Select a component on the left and choose an editing tool along the top. The inspector on the right shows the controls for that tool. Use Components and Inspector to expand the vehicle preview, then use 3D, Side, Front or Top to reset the camera.

Import a body, open Object Manager and Ctrl-select the pieces that belong together. Assign them to a panel, lock the assignment and apply. Use Move to check panel travel. A panel fused to the body still needs a cut in Fit.

## Version 0.18.0 — Edit engine bay

Load the original game PAK and fit the body. Cut or fit a separate hood first for a more reliable clearance check. Open **Edit engine bay** from the web sidebar or the Windows toolbar.

- **Generated** builds a compartment with a floor, firewall, side walls, raised wheel housings and radiator ledge.
- **Stock donor** crops the compartment from a game body independently of the chassis. Try Hamster, Bear, Cobra, Farmer, Sparrow, Pickup or Wrangel. Trim donor around mounts cuts clearance around the engine families, battery and radiator. It affects only the donor insert and can leave gaps.
- **Custom OBJ** fits a separate OBJ to the bay dimensions. Check orientation and reverse faces if needed. The project embeds the geometry source. The insert uses neutral game trim, with a limit of 8 MB and 20,000 triangles.

Adjust floor center, length, width and height in cm. X points forward, Y right and Z up. Refit bay estimates the dimensions again. Optional lining adds a floor and walls to a donor or imported compartment. The tool adds geometry to the fixed body. It leaves existing geometry in place. Use Collision Workshop separately for collision.

**Fit all mounts** replaces the three socket positions and rotations in the draft. The tool uses the selected template and checks the unscaled component dimensions. Drag an item from the list or select it and click. The gold ring shows the suggested mount. Overhead placement can snap to the compartment surface. Side view adjusts X and Z. Fine-tune XYZ and pitch, yaw and roll, then Preview. Apply updates the project, including Sockets. Remove shell keeps the current socket edits. Use Undo to revert a whole edit.

Show or hide the engine, battery and radiator separately. VRUM and SATAMA switch the preview engine only. These meshes come from the local game archive and are never baked into the body. The editor shows the main meshes without accessories. Negative numbers indicate potential hood clipping. A dash means hidden or no matching samples. Red marks show possible surface crossings. Clearance samples the closed hood underside, or estimates the body surface when the hood is fused. It checks the insert and visible components, excluding other body details and gameplay motion. Inspect the result in Move and test in game.

## Version 0.17.0 — Trunk lining and interior editor

Load the original game PAK, then fit your body and panels first. On the web, look below Import model or ZIP. On Windows, use the top toolbar. Both tools save their changes in your project when you choose Apply.

### Add trunk lining

Start with the estimated rear compartment. Teal shows the fitted lining in an overhead cutaway with the front facing up. Adjust the floor center, length, width and height in cm. X points forward, Y right and Z up. Use Floor only to close just the bottom. Preview, then Apply. Open the hatch in Move to check for gaps and wheel arch intersections. Refit after scaling a body.

The open tub stays on the body when the hatch moves. Inspect the cargo floor and rear opening in Collision Workshop.

### Edit interior

The fixed camera looks forward from between the seats. Adjust Editor camera to see around obstructions without changing the driving camera. Drag an item from the list or select it and click. The markers show pivots for the stock controls. Each item moves one existing component or assembly. Placing a shifter or handbrake restores it in Fit and hide trim mode. The radio moves the cassette socket as well.

The gold ring indicates the original fitted mount. Drop near it to snap there. Elsewhere, the tool uses the nearest body surface in range. Use the factory depth plane when a mesh is missing or an obstruction gets in the way. Fine-tune XYZ in cm and choose Preview. Reset part restores automatic placement. Imported props baked into an OBJ remain in the mesh.

Enter up to 24 letters, digits, dots, spaces or hyphens. Drag Dash name onto the passenger side. The backing strip aligns to the slope where possible. Adjust the letter height, relief depth and tilt, then Preview. Raised letters use body paint. The editor highlights the letters in gold for placement. Check the fit from outside as well.

## Version 0.16.0 — Smart Surface Cut

1. Import a body and open Fit. For a hatch, choose Hatch and place the hinge along the roof edge. Choose Trace on imported body (Trace on Windows), then Smart Surface Cut.
2. Click around the perimeter in order. Hover to preview the gold route. Add a point at each sharp bend, especially where glass meets the deck or the deck turns down at the rear. Right-drag to orbit and Shift-drag to pan.
3. Check the teal faces. The smaller side is selected first. To choose the other side, use Select interior and click inside the desired panel, away from the boundary. Use smaller side resets this choice.
4. Use Include face or Exclude face for individual original triangles, including disconnected trim. Restore face clears that override. Apply cut and open Move to check the hinge and panel travel.

Edge snap defaults to 8 pixels. Choose 4 or 16 pixels to adjust it, or Off to place points inside triangles. New vertices preserve interpolated texture coordinates. Set the preference for seams and creases to Strong for distinct panel lines or Off if the path keeps following an unwanted seam.

Use up to 128 points. If the route crosses itself or takes a shortcut, undo and add an intermediate point. A continuous route requires connected geometry. Clear 3D starts over. The original outline and edge-only 3D trace remain available.

## Version 0.15.0 — Side doors and cabin fit

In Frame, choose the side door count. The web editor also shows these controls under Parts → Body. For a coupe, choose 2 after Auto Assemble. The hood and hatch are independent. One door uses front left. Three doors add rear left to the front pair.

Unused doors are skipped at factory spawn and their mounts are removed. Named panels from the imported body stay fixed when their door is off. Separate door files, panel settings and collision edits are retained in the project for later use. Check Full build before export. A door opening must already be filled in the source mesh if you want a solid side. Use a fresh vehicle ID to test a new layout. Existing vehicles in a save may still carry previously attached parts.

New projects use Fit and hide trim for custom bodies. The editor samples the roof above the front seats and lowers the inside camera and dashboard controls on low cars. It removes the stock sun visors and hides the gear stick and handbrake meshes while retaining their gameplay logic. Fit controls to roof keeps those meshes and removes the visors only on low roofs. Original game placement preserves the previous behavior and is the default for older projects. Steering and cassette sockets receive the control offset at export. Check the driving view in game, particularly on open vehicles or models with roof accessories.

## Version 0.14.0 — 3D panel cuts

Open Fit, choose the panel, then start a trace or edit a saved cut. For a hood with a vertical front lip, either trace the top normally and choose Include face for the front triangles, or use 3D surface trace for the entire panel.

1. Right-drag to orbit. Hover over a triangle to see the nearest vertex. In 3D surface trace, click vertices in order around the edge, including the corners where the panel folds down. The loop closes automatically along mesh edges. Teal shows the selected patch. Undo removes the last edit.
2. Include face moves the entire clicked triangle with the panel. Exclude face keeps it on the body. Restore face removes an override. Clear 3D removes the loop, and Clear faces resets the overrides. Check the selection from both sides.
3. Choose Apply cut. Use Move to check hinge travel, then save the project. Check collision separately.

The 3D loop follows connected mesh edges and chooses the smaller enclosed surface by area. Use individual face picks for disconnected trim. Coincident triangles at the same coordinates are selected together. Outline gap and inward reach apply to the projected outline only. Changes to the imported geometry can invalidate saved picks.

## Version 0.13.0 — Box controls and mesh skin

In Collision Workshop, choose Add box for an 80 × 30 × 5 cm strip with mass off. Drag either colored endpoint to change the length and angle while the opposite end stays fixed. Use Side, Front or Top to work in a specific plane. Hold Shift for 5° snapping or Ctrl while starting a drag for symmetric resizing. Drag Pitch, Yaw or Roll horizontally in the viewport or type precise degrees in Transform.

Choose Generate from mesh → Mesh skin for thin collision on both visible and hidden surfaces. This includes seats and internal detail if present. Use separate components for moving panels. A real hole must exist in the mesh. Transparent faces still count. Inspect the coverage estimate and check openings from several views. Reduce spacing for narrow openings and increase the budget for missing pieces. Use Replace all unlocked collision to clear old solid fills if needed. Locked pieces remain. More shapes can slow the editor and game.

## Triangular collision

Select the component, then open Collision Workshop. Choose Add triangle in the browser or Tools → Draw triangle in Windows. Set the placement and width, then click three corners in Side view. Use Escape to cancel. A triangle creates a solid prism. Size X changes its longest edge, Y its width and Z its altitude. For manually drawn wedges, Position Y sets the lateral location. The near and far presets use the component's outer bounds, so inspect narrow pillars from Top or Orbit and adjust as needed. New manual triangles have mass off.

For automatic wedges, choose Generate from mesh → Surface and enable Use triangular prisms on tapered faces. This option uses sufficiently exposed mesh faces and retains boxes on broad rectangular sections. Generated triangles are replaced along with generated boxes on regeneration unless locked. Use Undo to compare the result. Existing manually drawn wedges remain unless you replace all unlocked collision.

Apply to vehicle and save your project to keep each wedge editable as a single shape. Each prism uses two convex pieces in the PAK. The browser reuses a precomputed right prism on the eight verified stock vehicle physics layouts. Unknown layouts need native Windows validation. Original cooked hulls remain in their original order. Check for overlaps, especially around opening doors. Test on a backup save.

## Version 0.11.0 — Exterior collision

New projects use Surface. Existing projects keep their saved preset and component edits. Pick Collision → Surface to switch automatic fitting. Open Collision Workshop for per-component control.

1. Choose Collision tools → Generate from mesh (Windows Tools → Generate from mesh). Surface samples the mesh from six directions, then fits thin boxes to continuous faces. Use Volume for the previous solid grid method.
2. For cars, start at 96 body boxes, 7.5 cm spacing and 5 cm thickness. Reduce spacing to see smaller details. Raise the budget if important patches are missing. Changing the budget does not enlarge the sampling grid. The coverage percentage estimates the area of sampled patches selected by the budget. It cannot guarantee physical coverage or predict handling.
3. Replace generated shapes keeps manual and locked shapes. Lock any adjusted generated boxes you want to retain. Replace all unlocked boxes also clears older unmarked boxes. Replace all unlocked collision removes unlocked primitives and disables existing unlocked cooked hulls. Use this last option only when you intend to rebuild all unlocked collision on this component. New generated boxes contribute to mass if any replaced active shapes did. Check physics settings before applying.
4. Check the side view. Blue outlines show attached component boxes in their closed position and are read-only. Edit those components separately to keep collision attached when opening or removing a panel. Use Visibility or Display to hide them.
5. Use Add box for missing strips. Drag the ends into place and check width from above. Undo reverses a generated layout or a completed drag.
6. Apply to vehicle, check panel travel in Move, and save the vehicle project. Openings smaller than the sample spacing, curved edges and interior recesses require inspection. Test the exported PAK on a backup save.

## Version 0.10.1 — Angled collision

Select a component and choose Collision Workshop under the main vehicle banner. In the browser, use the shortcut below Import or the Collision tab. Windows also has a banner shortcut. Apply to vehicle commits the preview as one project edit. Cancel returns to the vehicle.

- Collision tools → Generate from mesh (Windows Tools → Generate collision) fits angled boxes by default. A thin sloping panel can become one box. On larger meshes, broad sloping faces get rotated boxes before the remaining cells are merged. Flat sections and uncertain slopes keep grid boxes. Smaller cells can reveal more detail. Turn off Fit angled boxes on slopes to keep the grid layout. A Windows budget of 0 uses exact grid merging.
- To regenerate earlier fills, check Replace previous generated boxes (Windows calls these wireframe-fill boxes). Locked shapes and other existing collision are preserved. Check for overlap before applying. From 0.11.0 onward, replacement boxes inherit mass contribution if any replaced active shape contributed.
- Fit angled box lets you choose several steps with matching mode and mass. Fit selected steps encloses their corners and any gaps. Fit entire mesh fits the whole component and replaces only the checked boxes. Clear the selection first to add a box. Inspect the preview and use Undo if the fit covers an opening.
- The optional Sloped setting in Collision uses Balanced generation with one-box fits for thin sloping panels. Hand-cut outlines keep the existing split logic. Review travel in Move.

Open Collision, select the body, a door, hood, hatch (DoorTrunk) or windshield, then choose Open Collision Workshop. The editor works on the fitted component in local coordinates. Add boxes, spheres or capsules, edit hull transforms, move and resize shapes, set interaction and mass flags, or generate boxes from the mesh. Lock protects a shape from bulk edits and hides it in the shape editor. It still exports. Use NoCollision to disable it.

Apply to vehicle replaces that component's entire collision layout, including generated and manual boxes. Cancel discards the pending edit. Use Move with the collision overlay to inspect articulation. The outlines show enabled shapes, including locked ones. Shape colors indicate combined (teal), query (blue) or physics (gold) modes. The preview is geometric and does not simulate game physics.

Save the vehicle project after applying. Each component can be reset independently to the current generation settings. If geometry changes, export stops until you review and reapply or reset the affected component. Shape projects require the same compiled asset and fingerprint. Vehicle export writes a single PAK and checks the edited shapes against the rebuilt meshes.

On Windows install the collision tools with python -m pip install Pillow numpy scipy. Native convex cooking also needs the game's PhysX DLLs. Select the game installation under Source if necessary. Browser generation uses the local mesh and a downloaded Python runtime. It supports existing hull transforms, box merging and simplification. Creating new convex hulls requires Windows.

In Fit, start with Suggest cut or trace an outline, then choose Find seams. It checks for nearby mesh boundaries, changes of material and sharp creases within 8 cm. Inspect the result in the teal preview. Undo restores your previous points.

For sloped or curved panels, choose Exterior surface on the web or Follow surface depth on desktop. Inward reach then starts at the outer skin at each clipped vertex and stops at the body midpoint. For side doors, an additional limit of twice the reach or 25 cm behind the hinge, whichever is larger, avoids capturing deep cabin surfaces through openings. The outline still projects along the panel axis. Check recessed areas and overlapping trim. A small reach helps keep interior geometry in place.

Panel gap trims the moving panel inward in the outline plane and leaves the opening unchanged. Try 0.3 to 0.5 cm. Reduce the gap if short edges collapse. Existing projects default to hinge depth and zero gap. With surface depth or a gap enabled, Balanced and Detailed collision reserve space at the deepest inward corner of unrotated panels. Collision boxes approximate the outline. Inspect the boxes in Move.

The Fit editor highlights the cut surface in teal before applying. Turn Preview cut off for the original colors. Preview uses the same clipping as export, before lining and panel adjustments. Edits still project along the panel axis.

Choose Free, Vertex, Edge or Grid 1 cm. Vertex and Edge snap to nearby features of the visible triangle. Round corner replaces a selected point with five editable points along a quadratic curve. On a symmetric body, apply a door cut, select its opposite door, start a trace and choose Mirror opposite cut. Inspect the mirrored outline before applying.

Drag an X, Y or Z handle in Fit, Sockets or Collision to move the selection along that axis. In Fit and Boxes, hold Shift while dragging a handle to change size or Ctrl to rotate. Adjustments to fitted panels rebuild on release. Orbit if an axis points toward the camera.

Undo edit and Redo edit (Ctrl+Z and Ctrl+Y outside text fields) cover up to 50 project edits in this session. While tracing, undo and redo act on outline points instead. Apply or cancel to return to project history. Opening a project starts a fresh history. Desktop projects reference local source files, so keep them accessible.

Use Fit to start a trace or suggest a cut. Click around the panel in order. Click an edge to insert a point or drag a handle to move it. Outlines accept 3 to 128 points, including inward bends. Avoid crossing or touching edges.

Right-drag to orbit during a cut. Shift-drag or middle-drag to pan and scroll to zoom. Panel view (Home) restores the working angle. Clicks on the body use the visible triangle. Each cut still projects through the body along the panel axis, so check inward reach and inspect the opposite side before exporting.

Copy and Paste (Ctrl+C/V) transfer the whole outline within the editor, including between opposite doors. Flip U or V reflects the outline around its center. Delete removes the selected point. Arrow keys move it 0.1 cm in panel coordinates, or 1 cm with Shift. Undo and Redo (Ctrl+Z/Y) track up to 100 outline edits during the current trace. Click the viewport first if typing in a field.

Apply before saving or exporting. Reopen an applied outline with Edit cut on the web or Trace on desktop. Cancel discards pending edits and keeps the last applied cut.

To separate a fused hood, side door or hatch, use Auto Assemble first, then open Fit, choose the missing panel and select Suggest cut. The editor samples the exterior in a typical panel region. These are estimates. Check the highlighted corners, drag them to match the seams and adjust inward reach before applying. Use Trace for a manual outline if the estimate misses. Already separate parts need no cut.

Apply cut transfers the selected faces and interpolated UVs to a movable part. For a suggestion it places the hinge along the estimated edge. Reset panel removes that cut and restores its previous socket. Optional interior lining adds a reversed inner surface and edge strips. Turn it off for thick or double-sided meshes. Check the result in Full build and use Balanced or Detailed collision.

Move → Check body clearance samples panel vertices and face centers at 16 steps against the stationary body. It ignores the first few centimeters near closed seams. Warnings show the first sampled crossing for each panel. This check can miss contacts or flag minor intersections. It does not simulate game physics or check panel-to-panel contact.


Auto Assemble is available in Parts and Frame on the web and in the desktop toolbar. Load the original game PAK, import the body and any separate panels, then choose Auto Assemble. In a ZIP, check assignments before importing.

- Preserve positions uses one uniform scale and a shared origin. Use it when the files were exported together in the same units. It reads named groups in OBJ, GLB nodes and standard binary FBX model transforms.
- Smart fit also estimates positions for loose panels from the matching body group or the stock opening and nearby surface. It fits the selected bay mounts to the body. Check clearances before export.
- Both modes estimate hinges, use recognizable wheel groups to set wheelbase and track, and regenerate collision. Stock collision switches to Balanced. The game supplies the wheels. Check facing and wheel spacing on unusual vehicles, especially trailers or more than two axles.
- Disable orientation detection to use the Body orientation. Check Full build for unchanged game parts and Move for hinge travel. Use Fit for manual corrections and to mirror side-door adjustments. Undo assembly restores the previous fit until a project or new part is loaded.
- Intact panels baked into the shell stay there. Use Fit to trace those panels after assembly. Existing traces must be reset before reassembly. Bake nonstandard FBX pivots, rigs and transforms first.


START
Extract the ZIP and run Launch.cmd. Tested with Python 3.14 and Tk. PNG/JPG texture support uses Pillow (python -m pip install -U Pillow). Select UnderTheSandREDUX/Content/Paks/UnderTheSandREDUX-WindowsNoEditor.pak at startup. Only the original Steam game archive is required. No game assets are included.

AUTOMATIC COLLISION AND MOVEMENT
Collision offers Stock, Light, Balanced, Detailed, Sloped and Surface. New projects start on Surface. Projects from older versions use Stock until changed. Fitting runs on the closed mesh after scale, rotation, named group separation and panel cuts. Light uses up to 12 body boxes and 2 per panel, Balanced 48 and 4, Detailed 80 and 8. Balanced and Detailed use door opening boundaries when available. Automatic boxes appear in teal. Manual boxes remain editable and are added to the body collision.

Only fitted meshes get replacement boxes. Untouched stock parts and the windshield retain their original collision. The PAK keeps the indexed hull data but disables the old hulls on replaced parts. Generated shapes participate in mass and use simple collision for interaction checks. The approximation can span small gaps, mirrors, wheel arches or thin trim and can change handling. Inspect the overlay and test in a copied save.

Move lets you drag six individual sliders or play and pause a four-second cycle. Open all and Close all set the endpoints. Show collision boxes overlays fitted and manual boxes. The sliders preview the stock hinge travel in degrees, using the current socket positions. This is a visual clearance check, with no physical contact response or clipping detection. Export and project save always use the closed geometry.

FRAME AND FIT
Auto displays the imported body and fitted parts with a teal chassis reference from the selected Frame layout. Chassis only isolates the underframe. Custom only hides the guide. Full build shows the actual meshes used for export, including any unchanged stock doors, hood, hatch or windshield. The guide never adds triangles or collision to the PAK. Each reference is extracted from the lower portion of a stock body and can include some attached underbody details.

New body imports default to Replace whole part. Existing projects keep their original fit mode. If Full build still shows unwanted trim, change Body to Replace whole part and review the fit before exporting.

Frame selects one of seven stock layouts. The Hamster base class and four suspension points remain. The layout sets reference shell length and width before model scaling, wheelbase and track. Set dimensions before cutting. Select the engine bay separately to copy the engine, battery (socAccum) and radiator positions and rotations. Use Sockets to fine-tune them. The mounts do not move the body panels. Check hood clearance in game.

Fit selects a stock panel for a door, hood or hatch. Adjust XYZ size, local shift and pitch, yaw and roll around the hinge. Move the gold hinge with a drag on the web or a right-drag on desktop. Some stock meshes reuse paint for unsupported trim materials. Imported panels remain available under Current. Check both open and closed positions. Check the collision preset after changing a part.

To cut a panel, import a body, set its UV texture and place the hinge. Choose Trace, click 3 to 128 points in order around the panel and finish. Doors use a side view, hood uses top and trunk uses rear. Inward reach determines how much geometry behind the hinge is included. Use a small value to avoid cutting seats or trim. UVs interpolate across intersected triangles. The tool does not create interior faces, wall thickness or separate shapes for new edges. Reset the panel to undo a cut.

ZIP IMPORT
The import picker scans folders and one level of nested ZIPs. Check suggested part assignments and the shared texture. Leave a field blank to keep it unchanged. Texture-only ZIPs work too. Desktop projects reference selected files cached under %LOCALAPPDATA%/UTSVehicleWorkshop/Imported. Keep these files for future edits. The browser embeds selected files when saving the project. Limits are 128 MiB per file, 256 MiB selected, a 64 MiB nested ZIP scan budget and 512 MiB per browser archive.

For a combined OBJ with DOOR_FL, DOOR_FR, DOOR_BL, DOOR_BR and matching WIN groups, turn on named splitting in Frame. The importer omits named wheel groups. Wheel alignment uses the four wheel centers to fit the body to the suspension, overriding shell scaling on that body. Set the orientation first. Try Y up / +Z mirrored for the supplied sedan. Explicit panel imports and Fit overrides take priority. Unnamed doors can be traced. Check for baked windshields, interior geometry and fixtures overlapping stock parts.

UPGRADING TO 0.3.2
Re-export your project to restore visible damage on custom windshields. The exporter maps the original crack texture across the fitted glass, even on models without UVs. Keep the same VW ID and shortcut.

UPGRADING TO 0.3.1
New exports attach all four tires to their rims and the rims to the vehicle so they stay mounted across saves. Rebuild older PAKs with the same VW ID and shortcut. Back up your save and test with a newly spawned vehicle. This update does not repair loose wheels already recorded in a save.

FIRST BUILD
1. The stock Hamster supplies the four-door layout, interaction logic, suspension and collision. Migrating an Outback or Huntress project to the Hamster base resets sockets and collision boxes. Check the fit and save a new copy.
2. Parts lets you start with any existing shell, export a reference OBJ or import your own model. Select each of the eight parts separately. Doors, hood, hatch and windshield use local pivot coordinates and the donor's interaction logic. Exclude separate panels, wheels and service items from the body. Each import fits independently to its reference bounds. Correct the orientation, scale and offsets and press Apply part before switching parts. Whole-part mode discards original details on that part. The paint mode retains non-paint sections. Parts with no paint section default to whole-part mode.
3. Drag to orbit. Scroll to zoom. In Sockets or Collision right-drag a marker in the view plane. Use the numeric fields for precise placement, then click Move socket or Update box. Dimensions are full extents in cm. The boxes are body collision only. Choose Stock to retain the original convex hulls. Driver and engine mounting points can be moved. The program retains the standard engine attachment rules and factory engine. It does not implement a custom engine whitelist.
4. Tune adjusts wheelbase, track, height, drive layout, springs, damping, travel, brakes, steering, gear torque, gear speed thresholds and mass override. Mechanical changes may be superseded by game scripts or other mods. Check wheel clearance, seating, doors and panel fit in game.
5. Build generates an independent class, vehicle tag, door items, meshes and materials. Keep the permanent VW ID unchanged when revising a project. Generate a fresh ID for a different vehicle. Save project records local source paths and settings. Keep the original mesh files and texture accessible.
6. Export outside Paks. Close the game, back up saves, then copy the generated _P.pak to UnderTheSandREDUX/Content/Paks. On foot in an open area, press N for a portable export or Ctrl plus the selected function key for a classic export (F7 by default). The shortcut skips spawning if an instance of that class exists. No automatic world spawn or trader registration is added.
7. Test on a disposable save. Check startup, original vehicles, spawn, steering, lights, attachment and removal, driving and saving/reloading. Avoid removing a package referenced by an active save. Restore a pre-test save when uninstalling.

PROFILES
Installed mods is for this PC. It layers the spawn and windshield edits over recognized uncompressed v8 patch PAKs in numeric priority order. Keep the same mod stack. Each new Installed mods export needs a different key and must be built after the prior exports are installed. To update a lower layer, move that package and later Workshop packages outside Paks and rebuild in order. Duplicate Workshop IDs and reserved Workshop keys are checked in this profile only. Other mods can bind the same key.
Clean game builds directly from stock and exports at low priority. Use Installed mods with UTTAF so the vehicle shortcut and UTTAF grab collision work together. Replace the previous PAK when updating the same vehicle ID. Clean game and Installed mods keep the original car classes. Both override BP_Hero, Vehicle_DemoBase and _ITEM_Windshield_parent. Independently built patches touching those Blueprints can conflict. Rebuild after changing the game or mods. UTTAF compatibility is based on the installed packages, not a guarantee of compatibility with future releases.

IMPORT
Use triangulated static models with baked transforms. Up to 100,000 triangles per part, preferably much fewer for interactive preview. OBJ supports negative indices and UVs. GLB 2.0 supports embedded dense triangle geometry and node transforms. Binary FBX uses the UV set linked to layer 0. Without that link, it prefers set 0, then the first available UV set. Keep paint on the primary layer and lightmaps on a secondary layer. Reopen older FBX projects and rebuild the PAK to update their mapping. No rigging, animations, sparse accessors or compressed GLB geometry. For unsupported groups, prepare separate parts in a modeling tool.
For OBJ usemtl or GLB material names, use paint, glass, headlight, indicator, reverse or brake where supported. Use lighting materials only on the body. GLB and binary FBX support embedded base-color images. OBJ uses mtllib and map_Kd. Use Material Manager to review the assignments. Windshield retains the template material. Preview axes, panel offsets and markers are alignment aids, not a game physics simulation.

VERIFICATION
The archive writer reopens the PAK, checks its index, payloads, class tag, vehicle asset imports, mesh decoding and spawn reference. Actual spawn, save persistence, game handling and compatibility still require gameplay tests.

Spawn checks the ground ahead and then behind you. If all six spots are blocked or uneven, move to open ground and try again. Re-export older projects to update the shortcut. Stock panels reload closed. A rebuilt custom trunk lid remembers its last in-game opening or closing action.
