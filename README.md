# Photo Projector

Model from casual photos: find where each photo was taken from, then project them all onto one mesh. A handmade, low resolution photogrammetry. Requires Blender 4.2 or newer.

## Install

Edit > Preferences > Get Extensions > menu (top right) > Install from Disk, and pick the `.zip`.

## Use

In the 3D View, press `N` and open the **Photo Projector** tab.

### First photo

1. **Add Photo**.
2. **Set Perspective**: put the colored lines on real edges of the photo. The drawing in the corner shows where each numbered point goes. Use **2 Points** if you see a corner, **1 Point** if you face a wall.
3. Model over the photo.

### More photos, from any angle

1. Orbit to roughly the angle of the next photo, then **Add Photo**.
2. **Match to Model**: drag corners of the wireframe to where they are in the photo. The camera moves to fit. Four or more pins, far apart.

### Photo list

Click a photo to work on it. The folder swaps its image and keeps the camera, and the **X** removes the photo and its camera.

### View

**Back / Front** puts the current photo behind or in front of the model, and **Opacity** fades it.

### Texture

- **Project This Photo** projects the current photo. In Edit Mode, only onto the selected faces.
- **Merge All Photos** gives each face the photo that sees it best. **Collage** makes the choice random. Subdivide the mesh for smaller patches.

Assumes uncropped photos: the center of the image is the center of the lens.

## Build

```
blender --command extension build
```

## License

GPL-3.0-or-later
