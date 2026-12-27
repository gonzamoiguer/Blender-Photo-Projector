# Photo Projector

A simple Blender add-on to block out a scene from photos. It finds the camera perspective of a photo, so you can model over it and project the photo onto your mesh. Add more photos from other angles for a handmade, low resolution photogrammetry.

It's meant for quick, expressive modeling, not for accurate results.

![Setting the perspective of the first photo, and matching a second photo to the model](screenshot.png)

## Install

Requires Blender 4.2 or newer.

1. On this page, press **Code > Download ZIP**. Don't unpack it.
2. In Blender, go to **Edit > Preferences > Get Extensions**, open the menu at the top right and choose **Install from Disk**.
3. Pick the zip.

In the 3D View, press `N` and open the **Photo Projector** tab.

## Use

### First photo

1. Press **Add Photo**.
2. Press **Set Perspective** and drag the numbered points onto real edges of the photo. The drawing in the corner shows where each one goes.
   - **2 Points** if you see a corner, **1 Point** if you face a wall.
   - The yellow point goes on the floor. It becomes the center of the scene.
   - **Camera Height** sets the scale.
3. When the yellow cube looks like it's standing on the floor, press **Done**.
4. Model rough shapes over the photo.
5. Select them and press **Project This Photo**. In Edit Mode, it only affects the selected faces.

### More photos (optional)

1. Orbit to roughly the angle of the next photo and press **Add Photo**.
2. Press **Match to Model** and drag corners of your model to where they are in the photo. The camera moves to fit. Use four or more, far apart.
3. Select your model and press **Merge All Photos**. Each face gets the photo that sees it best. **Collage** makes the choice more random.

### Tips

- If the photo looks warped on big faces, subdivide them and project again.
- Looking through the camera, the projected photo blends in with the background. Orbit to see it on the mesh.
- The photo is saved in the mesh's UVs, so it stays attached when you deform it. Projecting again overwrites UV edits.
- Use uncropped photos. The add-on assumes the center of the image is the center of the lens.
- Add a separate camera for rendering, and keep the photo cameras where they are.

## About

This add-on was vibecoded: the code was written by AI. It works for me, but expect rough edges.

## License

[GPL-3.0-or-later](LICENSE)
