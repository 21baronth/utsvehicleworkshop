# Baron's Vehicle Workshop - Under the Sand Edition

Turn a 3D model into a standalone vehicle mod for **UNDER the SAND**. Fit the chassis, cut working doors and panels, place game components, and export a playable `.pak` with its own vehicle ID and spawn shortcut.

**[Open the web editor](https://21baronth.github.io/utsvehicleworkshop/dist/)** · **[Download for Windows](https://github.com/21baronth/utsvehicleworkshop/releases/latest)** · **[Read the illustrated vehicle guide (PDF)](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Guide-0.24.0.pdf)**

![Sierra with the bedbox lid raised, tailgate lowered and rear access doors open.](docs/sierra-move.png)

## What you need

- A copy of **UNDER the SAND** and its original game archive. The workshop reads the stock Hamster from your installation. No separate vehicle mod is required.
- A triangulated **OBJ**, **GLB** or **binary FBX**. You can also import a **ZIP** containing multiple parts and a shared PNG or JPEG texture.
- A backup save for testing. The editor previews geometry and movement. Check driving, damage and save persistence in the game.

## Build your first vehicle

1. **Load the game archive.** In the [web editor](https://21baronth.github.io/utsvehicleworkshop/dist/), click **Choose game PAK** and select the file below from your game folder. The first preview downloads the Python runtime. The browser processes your files locally.

   ```text
   UnderTheSandREDUX/Content/Paks/UnderTheSandREDUX-WindowsNoEditor.pak
   ```

2. **Import the body.** Select **Body → Import model or ZIP**. Check the suggested assignments, then run **Auto Assemble**. For a complete custom body, choose **Replace whole part**. Use **Full build** to spot stock panels that overlap your model.
3. **Set the frame before cutting.** In **Frame**, choose a chassis layout, align the wheel centers and set the side door count. For a two-door coupe, choose the front pair. The hood and hatch have their own slots.
4. **Fit the moving panels.** In **Fit**, use a separate mesh, choose a stock panel or trace one directly on the body. **Smart Surface Cut** follows folds and splits triangles. Check the teal selection and place the hinge before applying the cut.
5. **Check movement and collision.** In **Move**, choose **Check body clearance** and step through possible crossings with **Next**. Gold rings mark sampled crossings. Red highlights show which ones are near the current opening angle. Open each panel and turn on the collision overlay. If a shape blocks an opening, select the affected component in **Collision**, open **Collision Workshop**, edit its shapes and choose **Apply to vehicle**.
6. **Save the project**, then [export and install the PAK](#export-and-install). Keep the project so you can adjust the vehicle after testing.

## Assign parts without cutting

Import a body and open **Object Manager**. Click the model or search the source list. Hold **Ctrl** to select several objects, such as a door and its window. Choose **Front left door**, then **Assign**. Use **Lock** to protect the selection from reassignment and **Re-detect unlocked**. Apply the changes, then check the hinge in **Move**. The first application runs Preserve assembly on an unassembled body without traced cuts.

Expand an object or enable **Pick connected piece** to select a disconnected section of the mesh. **Hide** and **Isolate** only affect this view. **Exclude from export** removes geometry from the build. **Interior** and **Trim** remain attached to the body. Wheel references help position the chassis. If the panel shares continuous geometry with the shell, use **Fit** to trace its boundary.

## Customize the build

| Tool | What you can change |
| --- | --- |
| **Edit engine bay** | Generate a compartment, extract one from seven stock donors or import a separate OBJ. Enable **Adaptive bay** to fit the inner fenders, wheel housings, firewall, radiator support and hood seal. Enter the tire radius, width and clearance in cm. Check the visible engine, battery and radiator for interference from above and from the side. |
| **Edit interior** | Place gauges, radio, ignition, switches, pedals, shifter and handbrake from a fixed seat view. Add raised lettering to the dashboard. |
| **Move** | Review stock panel fit warnings and the suggested trunk lining. Auto-back adds 1.5 cm to detected single-sided panels, including older zero-thickness cuts. Turn it off to retain bare skins. Positive manual thicknesses take priority. **Seal cut edges** and **Back exposed cut faces** cover exposed surfaces along traced cuts. |
| **Add trunk lining** | Fit a floor or an open tub beneath the hatch. The lining stays attached to the body. Use **Fit rim to body** and **Enclose rear wheel wells** to cover the sides. **Floor only** skips both. Review cargo collision separately. |
| **Collision Workshop** | Generate shapes from the mesh, angle boxes along slopes, draw triangular prisms and lock shapes you want to keep. |
| **Tune** | Adjust drivetrain, suspension, steering, torque, braking and mass. Save a baseline before changing handling. |

![Overhead engine bay view showing a VRUM engine in orange, battery in purple and radiator in blue.](docs/engine-bay.png)

**Checking engine clearance** — Switch between the VRUM and SATAMA previews and toggle each component separately. Red marks flag possible intersections. Negative clearance means a part may protrude through the hood. Choosing a preview engine leaves the in-game engine selection unchanged.

## Export and install

1. Give each vehicle a unique **VW ID** and an unused shortcut. Keep the same ID when revising an existing vehicle.
2. Choose **Clean game** for an unmodified installation. For **Installed mods**, include every active `_P.pak` patch, including previously installed workshop vehicles. If you change an earlier patch, rebuild later vehicles in installation order.
3. Export to a working folder. Close the game, back up your saves and patches, then copy the generated file into `UnderTheSandREDUX/Content/Paks/`. Keep the filename, priority number and `_P.pak` suffix intact. Leave the original game archive in place.
4. Load a test save, stand on foot on open, level ground and press **Ctrl + F7** or your chosen shortcut. If nothing appears, check whether a vehicle with that ID already exists.
5. Drive, park, open the panels, save and reload. Panels can reload closed. Check that each still operates.

## Illustrated vehicle guide

The **[72-page illustrated guide](dist/Vehicle-Workshop-Guide-0.24.0.pdf)** walks through an SUV build and uses the Sierra ’98 pickup to demonstrate advanced editing. Use version 0.24.0 for the independent bedbox lid, drop-down tailgate and rear-hinged doors.

| Pages | Walkthrough |
| --- | --- |
| [3–7](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Guide-0.24.0.pdf#page=3) | Load the PAK, import a ZIP, assemble the vehicle and fit the frame |
| [8–15](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Guide-0.24.0.pdf#page=8) | Trace a hood, set hinges, check panel travel and tune handling |
| [16–22](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Guide-0.24.0.pdf#page=16) | Save, export, install, use the Windows edition and troubleshoot |
| [23–26](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Guide-0.24.0.pdf#page=23) | Set up the Sierra, assign the tailgate and refine collision |
| [27–28](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Guide-0.24.0.pdf#page=27) | Arrange cabin controls, add a dash name and inspect the pickup bed |
| [29–32](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Guide-0.24.0.pdf#page=29) | Compare engine bays, check clipping and trim a donor |
| [33–36](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Guide-0.24.0.pdf#page=33) | Tour the workspace and use Object Manager to group, lock and test Sierra panels |
| [37–39](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Guide-0.24.0.pdf#page=37) | Fit a hood, seal cut edges and inspect door crossings at the reported angle |
| [40–41](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Guide-0.24.0.pdf#page=40) | Fit a bed liner, cover the wheel wells and check the tailgate pivot |
| [42–46](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Guide-0.24.0.pdf#page=42) | Set up the adaptive bay, enter tire dimensions and check engine clearance in the Sierra |
| [47–49](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Guide-0.24.0.pdf#page=47) | Assign a separate bedbox lid and test it independently of the tailgate |
| [50–52](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Guide-0.24.0.pdf#page=50) | Fit rear-hinged access doors and inspect the in-game result after reloading |
| [53–54](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Guide-0.24.0.pdf#page=53) | Check exterior materials and fit the stock Pickup fuel door |
| [55–59](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Guide-0.24.0.pdf#page=55) | Diagnose missing panels, restore UVs and map stock materials |
| [60–62](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Guide-0.24.0.pdf#page=60) | Separate the rear access doors and set all four rear pivots |
| [63–66](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Guide-0.24.0.pdf#page=63) | Extract the Pickup filler recess and cut the bedside |
| [67–69](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Guide-0.24.0.pdf#page=67) | Assign the neck to Body and fit the hinged fuel door |
| [70–72](https://21baronth.github.io/utsvehicleworkshop/dist/Vehicle-Workshop-Guide-0.24.0.pdf#page=70) | Test the export on a copied save and troubleshoot the result |

Page 64 uses [pickup_recess.py](desktop/pickup_recess.py) from the extracted Windows ZIP. It reads the fixed recess from your original game PAK and writes a new OBJ. The web and desktop editors use the original Pickup fuel door when you choose **Pickup** under **Sockets → socFuelCap → Fuel cap donor**.

## Run locally

### Windows desktop

Download the Windows ZIP from [Releases](https://github.com/21baronth/utsvehicleworkshop/releases/latest) and extract the whole archive. Install Python 3.14 with Tk, then install the texture and collision dependencies.

```powershell
python -m pip install Pillow numpy scipy
```

Run `Launch.cmd` from the extracted folder, or [desktop/Launch.cmd](desktop/Launch.cmd) from a checkout.

### Web editor from source

From the repository root, run the following command and open [localhost:8080](http://localhost:8080/).

```powershell
python -m http.server 8080 --bind 127.0.0.1 --directory dist
```

### Project files

The two editions use separate project formats. Open a project in the edition that created it.

- **Web** — `.vwproject` embeds imported models and the shared texture. Select the original game PAK again when reopening the editor.
- **Windows** — `.utsvehicle` references local model and texture files. Keep those files in place. Retain any extracted ZIP assets in `%LOCALAPPDATA%\UTSVehicleWorkshop\Imported`.
