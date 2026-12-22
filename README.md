# Baron's Vehicle Workshop - Under the Sand Edition

> Unofficial community project by 21baronth. Read [IndieMax’s Modding Policy](https://steamcommunity.com/sharedfiles/filedetails/?id=3857664895) and the [project guidelines](MODDING_POLICY.md) before use or distribution.

[**Baron's Mod Hub**](https://21baronth.github.io/utsmods/) · Browse all UNDER the SAND mods and tools

A vehicle editor for **UNDER the SAND**. Import a model, fit working panels and game components, then export a vehicle `_P.pak` with its own ID. Choose a portable Vehicle Book listing or a dedicated Ctrl shortcut. The Workshop reads your original game archive and leaves it unchanged.

[Web editor](https://21baronth.github.io/utsvehicleworkshop/dist/) · [Windows releases](https://github.com/21baronth/utsvehicleworkshop/releases/latest) · [Sierra guide (PDF)](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Guide-0.31.0.pdf?rev=39e29a0102cb) · [Product manual (PDF)](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Product-Manual-0.31.0.pdf?rev=48d65152236a)

![The Sierra in the Workshop with its doors, tailgate and bedbox lid open](docs/sierra-move.png)

## Choose an edition

Both editions need `UnderTheSandREDUX/Content/Paks/UnderTheSandREDUX-WindowsNoEditor.pak` from your game installation. No separate vehicle mod is required.

| Edition | Runtime | Saved project |
| --- | --- | --- |
| Web | Desktop browser. The first load downloads a Python runtime. Models and game files are processed locally. | `.vwproject` embeds imported files. Select the game archive again in a fresh session. |
| Windows | Extract the full ZIP and run `Launch.cmd` with Python and Tk installed. | `.utsvehicle` references local files. Keep source models, textures and extracted ZIP contents in place. |

Open projects in the edition that saved them. Both export the same game format.

### Automatic Vehicle Book registration

[Creator kit and registration instructions](https://21baronth.github.io/utsmods/#vehicle-book) for custom packers. Built by 21baronth with assistance from OpenAI Codex (GPT-6).

Every export includes the Vehicle Book v1 registration. Re-export an existing project to add it. Choose a target based on how the player will spawn the car.

| Export target | Player requirements | How to spawn |
|---|---|---|
| UTTAF + Vehicle Book | UTTAF 2.17.1 with the [Vehicle Book 0.4.0](https://github.com/21baronth/uttaf/releases/tag/vehicle-book-v0.4.0) module. Road Rituals 1.0.1 is optional. | Press **N** on foot and select **Spawn**. |
| Clean game | Stock game | Press **Ctrl** and the chosen key. |
| Installed mods | Include all active patches at export time and rebuild when shared mods change. | Use your **Ctrl** shortcut. The Book is optional. |

The portable UTTAF target only needs the original game PAK to build. It leaves the player, vehicle factory and shared windshield files to the player's installation. Each vehicle carries its own glass. Vehicles with different permanent IDs can share the menu without reserving function keys.

Open **Export PAK → Vehicle Book** on the web or **Build** on Windows. A blank display name uses the dashboard name, then the permanent vehicle ID. Optional author, version and preferred spawn distance (950–2000 cm) travel with the PAK. Clear **Allow Add to Discovered** to offer spawning only. Use only information you want to share.

Keep the same ID for revisions. Close the game and replace the previous vehicle PAK, including any older shortcut edition of that ID. Restart the game to refresh the book. Back up your save first. If an older merged PAK still references that vehicle, rebuild it without the old version.

### Materials and textures

Choose **Material Manager** after importing a part. Pick a source material, an object or individual faces. Shift-click to select several faces. Assign a map, a game material or a body, interior or trim color, then apply the draft. Face assignments take priority over objects and source materials. The viewport samples UVs and export combines the diffuse maps into one DXT1 skin. The game windshield keeps its damage shader.

- **Web** accepts embedded GLB and binary FBX images. For OBJ, select the model, MTL and PNG or JPEG files together. You can also include a texture ZIP or import a ZIP containing the model and its maps.
- **Windows** looks for linked files beside the model. Install Pillow with `python -m pip install -U Pillow` for textures. With Blender installed, Windows can convert a trusted `.blend` scene to GLB in the background. Set `UTS_BLENDER` to the executable path if needed.
- **Troubleshooting** uses clickable UV and winding checks. Single-point samples often select palette colors. Use the primary FBX layer for paint and keep lightmaps on a separate layer. Older projects keep their shared texture workflow until you apply a Material Manager edit.

### Model fitting and collision

**View inverted** mirrors the exterior preview and picking horizontally to match the in-game camera. It leaves model coordinates and exported UVs unchanged.

Importing a body starts a fresh **Surface** collision profile. Fitted panels receive their own boxes. Unassigned stock templates no longer add collision. For an existing project, use **Collision → Rebuild collision from model**. Review prior Collision Workshop edits under **Review previous shapes**, or use Undo to restore the earlier setup.

For a bus or rear-engine car, select **Fit → Hood → Rear engine cover**. Use **Suggest cut** or trace the panel between the taillights. The teal area lifts from its upper edge. Check it with the **Hood** slider in **Move**. This keeps the hatch slot available. Position engine components separately. To change the surface of a saved cut, reset that panel first.

### Published release

[Version 0.31.0](https://github.com/21baronth/utsvehicleworkshop/releases/tag/v0.31.0) · [Windows](https://github.com/21baronth/utsvehicleworkshop/releases/download/v0.31.0/Barons-Vehicle-Workshop-Under-the-Sand-Edition-Windows-0.31.0.zip) · [Windows with both PDFs](https://github.com/21baronth/utsvehicleworkshop/releases/download/v0.31.0/Barons-Vehicle-Workshop-Under-the-Sand-Edition-Windows-0.31.0-offline.zip) · [Self-hosted web edition](https://github.com/21baronth/utsvehicleworkshop/releases/download/v0.31.0/Barons-Vehicle-Workshop-Under-the-Sand-Edition-Web-0.31.0.zip)

In **Frame → Side doors**, choose a preset or set each door separately. **Functional** opens and detaches in game. **Fixed** joins the closed panel to the body. **Removed** leaves the opening empty. For a door built into the body, separate it in **Object Manager** or trace it in **Fit** first. Choose **1 · Front right** to move entry and exit to that side. Check **Full build** and the driver position before exporting.

In **Sockets**, enable **Show item preview** to see a translucent guide at the selected mount. Choose **Frame item** to zoom in on the pivot, then drag an axis and orbit to check the fit. Dimensions show approximate X, Y and Z spans in centimeters. The driver pose and stock accessories are estimates. Switching between VRUM and SATAMA affects only the preview.

To refit an existing cabin, open **Sockets**, select **Driver** and choose **Fit driver, wheel and cassette**. If the model lacks a distinct seat, position **Driver** manually, then select the steering wheel and choose **Auto-place this point**. Moving **Radio** in **Edit interior** also moves the cassette, preserving its offset.

In **Sockets**, choose **Orbit point** or right-drag from **Cabin view**. Drag to orbit, Shift-drag to pan and scroll to zoom. Drag an axis to position the mount, then choose **Recenter on point**. Separate side doors return when you select an exterior mount or leave Sockets. For doors fused to the body, separate them first with Object Manager or Fit.

### Manual and Sierra guide

Select a cover to open a 0.31.0 PDF. The **product manual** (143 pages) covers setup, editing, specifications, backups and troubleshooting. The **illustrated guide** (172 pages) walks through an SUV build and an advanced Sierra pickup, with a fillable record on the final page for door layout, entry side, panel attachments, the export target, Vehicle Book discovery, fit warnings and reload results.

<p align="center">
  <a href="https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Product-Manual-0.31.0.pdf?rev=48d65152236a"><img src="dist/docs/product-manual-cover.png" width="30%" alt="Open the Vehicle Workshop product manual (PDF, 143 pages)"></a>
  &nbsp;
  <a href="https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Guide-0.31.0.pdf?rev=39e29a0102cb"><img src="dist/docs/sierra-guide-cover.png" width="62%" alt="Open the illustrated Sierra guide (PDF, 172 pages)"></a>
</p>

| Topic | Product manual | Illustrated guide |
| --- | --- | --- |
| **Check the cabin first** | [Remove a duplicate steering wheel, shifter or handbrake, pp. 106–108](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Product-Manual-0.31.0.pdf?rev=48d65152236a#page=106) | [Select, isolate and exclude the imported copies, pp. 136–138](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Guide-0.31.0.pdf?rev=39e29a0102cb#page=136) |
| **Side doors and entry** | [Compare Functional, Fixed and Removed, then test right-side access, pp. 135–138](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Product-Manual-0.31.0.pdf?rev=48d65152236a#page=135) | [Set up a single right door, align the driver and check the exit, pp. 166–171](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Guide-0.31.0.pdf?rev=39e29a0102cb#page=166) |
| **Vehicle Book and UTTAF** | [Choose an export target, install the module and troubleshoot, pp. 127-134](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Product-Manual-0.31.0.pdf?rev=48d65152236a#page=127) | [Export the Sierra on web or Windows, discover it, spawn and reload, pp. 158-165](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Guide-0.31.0.pdf?rev=39e29a0102cb#page=158) |
| **Panel Builder** | [Find openings, build panels in five modes and check collision, pp. 119-126](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Product-Manual-0.31.0.pdf?rev=48d65152236a#page=119) | [Fit mirrored bed liners and a moving tailgate backing, pp. 150-157](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Guide-0.31.0.pdf?rev=39e29a0102cb#page=150) |
| Game preview | [Check the assembled vehicle, driver and access zones, pp. 109-111](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Product-Manual-0.31.0.pdf?rev=48d65152236a#page=109) | [Compare the pickup views and check driver reach, pp. 139-142](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Guide-0.31.0.pdf?rev=39e29a0102cb#page=139) |
| Holder Manager | [Arrange up to ten mounts and check clearance, pp. 112-114](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Product-Manual-0.31.0.pdf?rev=48d65152236a#page=112) | [Fit four cans around the tire and rear door, pp. 143-145](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Guide-0.31.0.pdf?rev=39e29a0102cb#page=143) |
| Fit inspection | [Read the warnings, p. 115](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Product-Manual-0.31.0.pdf?rev=48d65152236a#page=115) | [Inspect the Sierra and review the remaining warnings, pp. 146-147](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Guide-0.31.0.pdf?rev=39e29a0102cb#page=146) |
| Clearance fixes | [Choose corrections and test the export, pp. 116-118](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Product-Manual-0.31.0.pdf?rev=48d65152236a#page=116) | [Review a four-warning example and retest, pp. 148-149](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Guide-0.31.0.pdf?rev=39e29a0102cb#page=148) |
| Start a build | [Choose a task and set up the editor, pp. 2–4](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Product-Manual-0.31.0.pdf?rev=48d65152236a#page=2) | [Choose a build and import a model, pp. 2–4](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Guide-0.31.0.pdf?rev=39e29a0102cb#page=2) |
| Whole-panel cuts | [Trace a folded lid and repair a selection, pp. 97–98](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Product-Manual-0.31.0.pdf?rev=48d65152236a#page=97) | [Choose a panel and trace a lid in six clicks, pp. 126–128](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Guide-0.31.0.pdf?rev=39e29a0102cb#page=126) |
| Trunk lining | [Seal the gaps beside the taillights, p. 103](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Product-Manual-0.31.0.pdf?rev=48d65152236a#page=103) | [Compare a folded trunk lid with the Sierra tailgate, pp. 132–133](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Guide-0.31.0.pdf?rev=39e29a0102cb#page=132) |
| Save and reload | [Test a custom main hatch and diagnose a reset, pp. 104–105](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Product-Manual-0.31.0.pdf?rev=48d65152236a#page=104) | [Compare open and closed saves in game, pp. 134–135](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Guide-0.31.0.pdf?rev=39e29a0102cb#page=134) |
| Tune profiles | [Compare all eight handling profiles, pp. 99–100](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Product-Manual-0.31.0.pdf?rev=48d65152236a#page=99) | [Apply Heavy cargo and check the Sierra, pp. 129–131](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Guide-0.31.0.pdf?rev=39e29a0102cb#page=129) |
| Desktop Quick guide | [Open help with F1 and check the offline books, pp. 101–102](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Product-Manual-0.31.0.pdf?rev=48d65152236a#page=101) | [Use the clickable covers and offline ZIP, pp. 124–125](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Guide-0.31.0.pdf?rev=39e29a0102cb#page=124) |
| Backups and updates | [Protect a save and maintain a build, pp. 89–93](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Product-Manual-0.31.0.pdf?rev=48d65152236a#page=89) | [Back up, reopen and update a build, pp. 119–121](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Guide-0.31.0.pdf?rev=39e29a0102cb#page=119) |
| Help and testing | [Troubleshooting and support, pp. 94–95](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Product-Manual-0.31.0.pdf?rev=48d65152236a#page=94) | [Troubleshooting and support, pp. 122–123](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Guide-0.31.0.pdf?rev=39e29a0102cb#page=122) · [Fillable build record, p. 172](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Guide-0.31.0.pdf?rev=39e29a0102cb#page=172) |
| Socket previews | [Show item preview and Frame item, pp. 83–84](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Product-Manual-0.31.0.pdf?rev=48d65152236a#page=83) | [Inspect the wheel and cassette, pp. 109–110](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Guide-0.31.0.pdf?rev=39e29a0102cb#page=109) |
| Cabin fitting | [Fit the driver, wheel and cassette, pp. 85–87](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Product-Manual-0.31.0.pdf?rev=48d65152236a#page=85) | [Adjust the seat, wheel and radio, pp. 111–113](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Guide-0.31.0.pdf?rev=39e29a0102cb#page=111) |
| Equipment | [Panel and equipment clearance, p. 88](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Product-Manual-0.31.0.pdf?rev=48d65152236a#page=88) | [Compare engines, inspect the bedbox and check the saved cabin, pp. 114–116](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Guide-0.31.0.pdf?rev=39e29a0102cb#page=114) |
| Socket cameras | [Camera controls and automatic door hiding, pp. 79-82](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Product-Manual-0.31.0.pdf?rev=48d65152236a#page=79) | [Orbit, move and recenter a Sierra mount, pp. 103-108](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Guide-0.31.0.pdf?rev=39e29a0102cb#page=103) |
| Material Manager | [Import maps, assign finishes and check UVs, pp. 70–73](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Product-Manual-0.31.0.pdf?rev=48d65152236a#page=70) | [Give the Sierra a two-tone finish, pp. 92–96](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Guide-0.31.0.pdf?rev=39e29a0102cb#page=92) |
| Automatic collision | [Check orientation and rebuild a profile, pp. 74–76](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Product-Manual-0.31.0.pdf?rev=48d65152236a#page=74) | [Inspect the body and moving panels, pp. 97–98](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Guide-0.31.0.pdf?rev=39e29a0102cb#page=97) |
| Rear engine covers | [Choose the surface and check hinge travel, pp. 77–78](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Product-Manual-0.31.0.pdf?rev=48d65152236a#page=77) | [Cut a bus cover and test it after reloading, pp. 99–102](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Guide-0.31.0.pdf?rev=39e29a0102cb#page=99) |

For trunk lining and cargo, see [manual pages 61-69](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Product-Manual-0.31.0.pdf?rev=48d65152236a#page=61) for floor reuse, rear wall options and support boxes. [Test cargo on page 65](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Product-Manual-0.31.0.pdf?rev=48d65152236a#page=65) explains the dimensions and offsets. [Page 67](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Product-Manual-0.31.0.pdf?rev=48d65152236a#page=67) covers the warning messages.

Follow [the Sierra bed and tailgate walkthrough on pages 81-85](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Guide-0.31.0.pdf?rev=39e29a0102cb#page=81), then [try the same can upright and on its side on pages 86-88](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Guide-0.31.0.pdf?rev=39e29a0102cb#page=86). [Pages 89-91](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Guide-0.31.0.pdf?rev=39e29a0102cb#page=89) show the in-game drive, reload and upright can test.

For wheel fitting, see [the controls and troubleshooting steps on manual pages 56-60](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Product-Manual-0.31.0.pdf?rev=48d65152236a#page=56) or [the Sierra walkthrough on guide pages 73-80](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Guide-0.31.0.pdf?rev=39e29a0102cb#page=73). If you previously shifted the body to center the wheels, [compare the two projects on page 74](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Guide-0.31.0.pdf?rev=39e29a0102cb#page=74) before changing offsets.

## Workspace

Open **Quick guide** below the viewport in either edition. On Windows, **F1** opens the same window. Click a cover to open the Product manual or the illustrated Sierra guide. The offline Windows package includes both books. The standard package uses the Workshop site unless the matching PDFs are in its `docs` folder.

The **left panel** selects a vehicle base and component. The **tool strip** chooses what to edit. The **inspector** on the right shows the controls for that selection. The **top bar** handles project history, saving and PAK export.

In the **viewport**, drag to orbit, Shift-drag to pan and scroll to zoom. **Auto** shows an imported body against a teal chassis reference. **Full build** also shows stock parts included in the export.

### Fit cargo holders

Open **Sockets → Holder Manager**. New projects start with four upright body mounts. The manager reads the saved positions of older projects and includes any inherited hatch mounts. Use **Straighten all** to remove the old tilt while keeping the facing direction.

1. Set **Count** from 0 to 10. For automatic placement choose Pickup, Car, Van, Camper or Truck and use **Arrange all**. This replaces the current layout. Reducing the count removes mounts from the end of the list.
2. Select a numbered mount. Choose **Body**, an enabled door or the hatch. Drag the marker onto the panel or enter vehicle coordinates in centimeters and press **Set**. **Snap to surface** measures the outer skin. Choose **Custom** and clear **Keep upright** to adjust pitch and roll.
3. **Mirror** adds an opposite mount. **Distribute evenly** aligns the row on the selected panel and face. Inspect the ends and avoid wheel arches, windows and fuel access.
4. Preview gasoline, oil or water cans, or show the empty bracket. These are fitting guides. Install the actual holders and containers in game.
5. Use **Check clearance**, then **Apply holders**. Check the doors in **Game preview** with the **Move** controls. **Inspect fit** and export also check approximate clearance against tires, other mounts and sampled panel motion.

Once applied, Holder Manager replaces the four original holder checkboxes. Apply a count of zero to remove all holder sockets, including those on the hatch. Undo restores the preceding layout.

### Inspect the fit before export

1. Open **Sockets → Inspect fit**. Select a warning to jump to its mounting point. In Windows, use **Inspect selected point** or double-click a row.
2. Choose **Driver pose**. The blue figure uses measured seated joints. The orange ring follows the steering wheel socket. Play the estimated steering sweep to check reach, then center and pause to adjust the wheel. The overlay is visible through the body.
3. Leave **Move wheel with driver** checked to preserve your column adjustment when moving the seat. Clear it to keep the wheel fixed. The camera, entry target, exit target and landing point follow the driver. Moving the radio shifts the cassette by the same amount.
4. Choose **Access zones** to see the entry and exit boxes, the landing point and the estimated fuel clearance. Rotate under the body to check for obstructions. Click the active view again to close it.
5. Check suggested panel crossings in **Move** and engine component conflicts in **Edit engine bay**. The equipment check uses the selected preview engine, battery and radiator. Installed components can differ.

If inspection flags a door, low rear flap or radiator, choose **Review clearance fixes**. Check the proposed changes one by one, clear any you want to skip and choose **Apply selected fixes**. One **Undo** restores the previous fit, including the shovel mount. Run **Inspect fit** again before export.

- For named front doors, the tool tests a hinge near the outer edge, a small seam and an adjustment to any loose inner trim catching on the body. Glass stays with the door.
- For a shallow flap below the rear floor, confirm you want it to open downward before accepting the change.
- For a radiator overlap, check the selected engine first. The tool tests the rotated components against each other, the hood, body and liner. It can resize a generated adaptive bay.
- If no adjustment passes, the warning remains. Check the panel in **Move** or adjust the mounts in **Edit engine bay**. The tool skips custom panel collision, existing panel fits and separate replacement files.

**Export PAK** runs the inspection again. Use **Back to editor** to make changes or **Export with warnings** after reviewing the findings. The tests sample geometry and possible interaction paths. Always try entry, exit, refueling and panel movement on a test save.

### Inspect the assembled vehicle

Open the **Auto** menu in the viewport and choose **Game preview**. The Workshop adds wheels at their calculated ride height, tinted glass, the engine, battery, radiator and cabin controls. The preview uses representative stock equipment from your game PAK. **View inverted** starts on for these views to match the game’s left and right sides. Leaving the preview restores your previous setting.

- Rotate the view under the vehicle after changing the track width. Both axle ends should sit inside the wheels. Re-export older builds to apply the new shaft length and brake placement.
- In **Frame**, enable **Live tire clearance**. Try **Left lock** and **Right lock** to check full steering and compression together. Use the sliders to test them separately. Red marks show possible contact with fixed geometry.
- In **Move**, open the hood and doors. If a donor hatch floats above your model, fit a replacement or clear **Include hatch / tailgate** if you want a fixed rear panel.
- Choose **Cabin cutaway** for a closer look at the steering wheel, pedals, dashboard and center console. The roof and side doors are hidden for inspection. Orbit, pan and zoom as usual.
- **Sockets** also offers **Shovel** on an enabled main hatch or tailgate. Select the point to inspect its item guide or clear it under **Optional points**.

The preview leaves the saved mesh and PAK unchanged. Check the actual equipment loadout, lighting, glass and suspension behavior in game.

| Tool | Purpose |
| --- | --- |
| Parts | Import OBJ, GLB, binary FBX or ZIP files. Windows can also open Blender projects through Blender. Adjust orientation, size and offsets. Use Material Manager to assign textures. |
| Frame | Fit wheel arches, set shell dimensions, choose door count and cabin layout. |
| Fit | Place stock panels or cut a continuous mesh. Smart Surface Cut follows folds and supports individual face overrides. |
| Move | Preview hinges, check clearance and choose which panels to include. |
| Sockets | Place attachments one at a time with Previous and Next. Use **Frame item** to inspect a part up close or **Orbit point** to rotate around the mount. Side doors stay hidden for the driver, steering wheel and cassette. Auto-place estimates one point or all enabled points. Use **Holder Manager** for cargo mounts and **Optional points** for other accessories. |
| Collision | Review body and panel coverage. Collision Workshop provides detailed editing, angled boxes and triangular prisms. |
| Tune | Preview a handling profile or adjust drivetrain, suspension, steering, braking, torque and mass individually. |

The **workshops** below the component list handle larger edits. Object Manager groups source geometry into working parts. Edit interior places controls and dashboard lettering. Add trunk lining fills missing cargo surfaces. Edit engine bay fits generated, donor or custom compartments.

## Build workflow

**Choose a base and assemble the model.** Seven stock layouts provide shells and mounting points. Imported models stay in the project when the base changes. All builds use the Hamster runtime template. Preserve keeps shared model coordinates. Smart fit estimates positions for loose pieces.

**Check the cabin before placing sockets.** Turn off **Show item preview**. If a solid steering wheel, shifter or handbrake remains, open **Object Manager**. Select the imported copies with **Pick connected piece** and Ctrl-click. Use **Isolate** to check that the column, dashboard and console are clear. Choose **Show all → Exclude from export → Assign → Apply objects**. **Hide** only affects the preview. If the pieces are welded to the dashboard, separate them in a copy of the source model. [Follow the illustrated cabin check](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Guide-0.31.0.pdf?rev=39e29a0102cb#page=136).

**Center the wheels.** Auto Assemble uses named wheel groups first. When they are missing or uneven, it looks for two matching openings on both sides of the body. For an existing project, select **Frame → Fit wheel arches** to adjust the axles without moving the body or its hinges. Clear **Estimate track and height** to preserve those settings. Check the dashed tire outlines in **Side** view. **Tune → Axle shift X** moves both axles together, with positive values toward the nose.

**Check tire clearance.** The workshop measures the largest radius and width across the original game’s tire meshes. With **Estimate track and height** enabled, fitting tries different track widths and tire scales through the steering range. It sets the upper hub limit on the exported vehicle. Existing builds keep their old settings until you refit them. **Tune → Restore stock tire size and limit** clears the custom tire scale and compression limit.

Enable **Live tire clearance** in Frame or Tune. Drag the suspension slider below zero for droop or above zero for compression. Use the lock buttons to test steering at full compression. Increasing travel preserves the fitted upper limit. Refit the arches after moving the wheel mounts or changing the body. Teal outlines show the estimated tire volume. Red outlines and highlighted faces flag possible contact with the fixed body, including hidden surfaces. The preview uses cylinders and estimates ride height. It cannot know which tire is mounted in a save, predict ground penetration under heavy loads, or check movable panels. Test the final vehicle in game.

**Choose a handling profile.** In **Tune**, preview Road comfort, Street sport, Rally, Off-road trail, Rock crawler, Heavy cargo or City bus. **Apply profile** changes suspension, steering, brake pressure, torque and gear speeds in one edit. It keeps the wheel fit, mass and drivetrain. **Undo** restores your previous values. **Stock handling** resets these percentages to 100 and links rear damping. Check tire clearance and test the result with your usual load.

**Tune the suspension.** In **Tune**, clear **Link rear damping** to adjust the rear axle separately. **Extra damping** keeps stock springs and sets damping to 135%. **Firm springs** sets spring strength to 120% and damping to 80%. Both presets link the axles. The stock reset returns springs and damping to 100%. Use Undo to recover a custom setting. Compare each setup empty and loaded on the same route. A setup that reduces wheel lift can still increase tread overlap.

If detection fails, check the body orientation and separate the tires in Object Manager. A fused wheel, covered arch or extra axle can obscure the openings. Adjust wheelbase and track manually in Frame if needed. Check actual tire clearance in game.

**Fit the moving parts.** Assign a door and its window to the same role in Object Manager. Use Fit when a panel shares continuous geometry with the body. If a trunk lid swings into the cargo space, use **Move → Refit hinge to open upward**. Choose **Drop-down tailgate** for a bottom hinge. Clear **Include hatch / tailgate** to omit the moving part.

**Cut across a bend.** In **Fit**, start a new **Outline** trace. **Whole panel** is on by default. Right-drag to orbit and click along the rim on both sides of the fold. For a trunk lid, include the rear face between the lamps. Check that both surfaces turn teal. Correct individual triangles with **Include face** or **Exclude face**, apply the cut and test the hinge in **Move**. Existing cuts keep their saved reach. To upgrade one, enable **Whole panel** and move the corners onto the actual surfaces or retrace the rim.

**Line the trunk.** Open **Add trunk lining** after fitting the wheels and panels. Choose **Floor only** or **Walls only** to keep existing surfaces. **Auto** leaves a drop-down tailgate open. For a trunk lid that turns down between the taillights, include the vertical faces in the moving hatch cut. The fixed rear wall then stops below those faces, including in **Full** mode. In **Rear opening**, clear **Show closed lid** to inspect the opening. Use **Side** to check the rear tire at full compression and the closed hatch or bedbox lid. **Refit to rear body** resets dimensions and keeps your options. On an imported body, **Surface** collision adds support beneath the lining and keeps the rear cut clear. Inspect the result in **Collision Workshop**. Stock collision stays unchanged. Reapply any custom body collision after changing the lining.

**Check the floor and load.** **Reuse existing floor when detected** looks for a continuous deck and keeps its visible surface. Automatic collision fills uncovered areas around flat supports. For a raised false floor, clear this option and enter the new floor height. Select **Walls only** to leave the original floor collision alone.

Choose **Test cargo** in the lining editor. Select **Main bed** or **Bedbox**, enter length, width and height in cm, then set the offsets from the compartment center. Positive X moves forward and positive Y moves right. Press **Preview**. **Side** shows the test load and a gold line at the lowest lid clearance. A warning identifies a collision risk, less than 1 cm of space, or an uncertain measurement. Use **Swap length and height** to try the load on its side. The Sierra bedbox has about 16.5 cm of usable height at the center with Surface collision. A 20.4 cm can needs to lie on its side.

The editor checks a rectangular load against sampled panel positions at intervals of up to 2°. Results marked **Mesh estimate** need a collision check in game. Test dimensions are saved with the lining. The test load adds no geometry or items to the vehicle.

**Fit the engine bay.** Open **Edit engine bay** and use **Refit bay** after changing the body. Leave **Adaptive bay**, **Fit inner fenders to body** and **Steering and suspension housings** enabled to keep the lining inside the existing wheel wells. This also trims stock donor and custom bay geometry around the front tires. Clear **Generated floor** if your model already has a floor. Review the mounts and hood clearance before applying.

**Check attachments and collision.** Review socket estimates and engine clearance. Omitted mounts disappear from the placement steps, markers and exported PAK. Their positions stay in the project, so you can restore them later. This leaves any geometry already modeled into the body intact. Frame changes refit Surface collision. Previous Collision Workshop shapes remain available for review. Traced panels can limit shell resizing.

**Save the project and export a test PAK.** Give each vehicle a unique ID. Choose **UTTAF + Vehicle Book** for a portable car or reserve a distinct Ctrl shortcut for each classic export. Keep its ID when revising it. Use Clean game for a stock installation. Clean exports load below UTTAF. To keep the vehicle spawn shortcut with UTTAF, choose Installed mods and include every active patch. Re-export after updating your mods, then replace the previous PAK for that vehicle ID.

## Close gaps with Panel Builder

[Panel Builder reference](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Product-Manual-0.31.0.pdf?rev=48d65152236a#page=119) · [Sierra walkthrough with coordinates and screenshots](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Guide-0.31.0.pdf?rev=39e29a0102cb#page=150)

Finish fitting the model, cutting moving parts and adding the trunk lining first. Open **Workshops → Panel Builder**. For a gap along the trunk wall, select **Body** and **Hide moving parts**. For a backing that should open with the lid, choose **Trunk / tailgate**. Fitted doors, the hood and a separate bedbox lid can also carry panels.

1. Choose **Find openings** to highlight simple closed rims. Click a blue edge or choose a perimeter from the list. **Frame** centers the selection. Check it from several angles before **Fill selected**. Windows and wheel arches can also appear in the list. Nothing fills automatically.
2. For a manual repair, choose **Stop finding** and click the points in order. Drag points to move them. Use **Snap** for vertices, edges or surface hits. Enter XYZ in centimetres to extend into empty space. Drag the background to orbit, right-drag to pan and scroll to zoom.
3. Choose the material and thickness. **Lining** uses a fixed trim color. **Project texture** uses the current texture atlas. A tile size of zero fits the UV projection to the panel. Use angle and U/V offsets to place it. Leave **Collision** off for cosmetic repairs. Inspect generated collision in Collision Workshop before putting cargo inside.
4. Name the piece. **Mirror** creates a reflected copy across the centerline and pairs left and right doors when possible. Clear **Include in preview and PAK** to keep an editable piece out of the build. **Apply panels** saves the set to the current project. Check **Move** and **Game preview**, then save the project. Replacing the body clears the set.

| Mode | How to use it |
| --- | --- |
| Fill outline | Trace 3–128 points around a gap. Concave outlines work. Keep the edges from crossing. |
| Bridge edges | Click the ends of the first edge, then the ends of the second in the same direction. |
| Extrude | Trace a base and enter a signed depth along its normal. Clear **End cap** for an open recess. |
| Follow surface | Trace the rim. Interior samples follow nearby faces on the selected part within **Reach**. Unsupported areas span the gap. |
| Box | Mark opposite XY corners. The first point sets the base height. Signed depth sets the other end. |

## Engine bay controls

Select Engine, Battery or Radiator. Use **R** to switch Move and Rotate. The arrow keys and Page Up / Page Down follow the axis hints. The step selector uses centimeters or degrees. **Shift** multiplies the step by ten.

**Ctrl+Z** undoes an edit. **Ctrl+Y** or **Ctrl+Shift+Z** redoes it. **Home** reverts just the selected part. Use shortcuts outside text fields. **Apply** commits the session and **Cancel** discards it. Red marks indicate possible clipping. VRUM and SATAMA only change the preview.

## Testing in game

Back up your save and close the game. Copy the exported file into `UnderTheSandREDUX/Content/Paks/` with its generated filename intact. Stand on foot in an open area and press **N** for a portable car, or **Ctrl+F7** or your chosen shortcut for a classic export. Check driving, panel movement, fuel and save persistence on a test save.

## Development

The shared model and export logic lives in [desktop](desktop/). The [web worker](dist/worker.js) loads that code from the Windows ZIP. Rebuild the Windows ZIP after Python edits. The [tests](tests/) include geometry checks and integration tests that read a local game archive.

Run the desktop editor from the repository root with Python 3.14 and Tk.

```powershell
python -m pip install Pillow numpy scipy
.\desktop\Launch.cmd
```

For web development, serve [dist](dist/) and open [localhost on port 8080](http://127.0.0.1:8080/).

```powershell
python tools/package_release.py
python -m http.server 8080 --bind 127.0.0.1 --directory dist
```

To build Windows with both PDFs included, run `python tools/package_release.py --offline --output-dir output/desktop`. The default build keeps the shared browser runtime small by bundling the covers and site links.

Run the preview and workspace checks from the same directory.

```powershell
python tests/desktop_books.py
python tests/whole_panel.py
python tests/wheel_arch_test.py
python tests/preview_reuse.py
python tests/workspace_controls.py "C:\path\to\UnderTheSandREDUX-WindowsNoEditor.pak"
```

## Credits

Built by 21baronth with development and documentation assistance from OpenAI Codex. The web editor uses Pyodide and the integrated Collision Workshop uses [Three.js](dist/collision/web/vendor/LICENSE). Game assets come from your local installation.
