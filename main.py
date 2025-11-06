# Blender animation script: animate_rocket.py
# Usage:
# 1) Place rocket.obj and flight.csv in the same folder as this script or adjust the paths below.
# 2) Open Blender, switch to Scripting workspace, open this script and Run Script.
#    Or run headless: blender --background --python animate_rocket.py
#
# What it does:
# - Imports the provided OBJ as an object named "Rocket"
# - Reads flight.csv (time_seconds,x,y,z,roll_deg,pitch_deg,yaw_deg)
# - Creates keyframes for location and rotation_euler (Blender uses radians)
# - Maps time (seconds) to frames using FPS (default 24)
#
# Notes:
# - The CSV should have a header; lines starting with # are ignored.
# - Coordinates in the CSV are assumed to be meters and already in Blender's coordinate system (X,Y,Z).
# - Rotations are provided in degrees in the CSV and converted to radians here.

import bpy
import os
import math
import csv
import mathutils
import math

# ----- User tweakables -----
OBJ_PATH = os.path.join(os.path.dirname(__file__), "data/macha.obj")
CSV_PATH = os.path.join(os.path.dirname(__file__), "data/flight.csv")
FPS = 24  # frames per second to map seconds -> frame number
OBJECT_NAME = "Rocket"  # name to give the imported object
START_FRAME_OFFSET = 1  # Blender frames start at 1

# ----- Helpers -----
def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False, confirm=False)

    for block in bpy.data.meshes:
        bpy.data.meshes.remove(block, do_unlink=True)

def import_obj(path):
    if not os.path.exists(path):
        raise FileNotFoundError(f"OBJ not found: {path}")
    bpy.ops.import_scene.obj(filepath=path)
 
    imported = bpy.context.selected_objects
    if len(imported) == 0:
        raise RuntimeError("No objects imported from the OBJ.")
    
    bpy.ops.object.select_all(action='DESELECT')
    for obj in imported:
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
    bpy.ops.object.join()
    obj = bpy.context.active_object  # the joined rocket mesh

    obj.name = OBJECT_NAME

    bpy.ops.object.join()
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

    # Compute bounding box dimensions
    bbox = [obj.matrix_world @ mathutils.Vector(corner) for corner in obj.bound_box]
    xs = [v.x for v in bbox]
    ys = [v.y for v in bbox]
    zs = [v.z for v in bbox]

    dx = max(xs) - min(xs)
    dy = max(ys) - min(ys)
    dz = max(zs) - min(zs)

    # Identify which axis is the longest (rocket body)
    dims = {'X': dx, 'Y': dy, 'Z': dz}
    longest_axis = max(dims, key=dims.get)
    print(f"Longest axis is {longest_axis}")

    # Rotate to align longest axis to Z
    if longest_axis == 'X':
        # Rotate +90° around Y to make X → Z
        obj.rotation_euler = (0, math.radians(90), 0)
    elif longest_axis == 'Y':
        # Rotate -90° around X to make Y → Z
        obj.rotation_euler = (math.radians(-90), 0, 0)
    else:
        obj.rotation_euler = (0, 0, 0)

    bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)

    # Recalculate bounding box after rotation
    bbox = [obj.matrix_world @ mathutils.Vector(corner) for corner in obj.bound_box]
    xs = [v.x for v in bbox]
    ys = [v.y for v in bbox]
    zs = [v.z for v in bbox]

    # Find which end is wider (the fincan)
    top_z = max(zs)
    bottom_z = min(zs)
    midpoint = (top_z + bottom_z) / 2

    top_slice = [v for v in bbox if v.z > midpoint]
    bottom_slice = [v for v in bbox if v.z <= midpoint]

    def width(slice_pts):
        xs = [v.x for v in slice_pts]
        ys = [v.y for v in slice_pts]
        return max(max(xs) - min(xs), max(ys) - min(ys))

    width_top = width(top_slice)
    width_bottom = width(bottom_slice)

    # Flip if the wider end (fincan) is at the top
    if width_top > width_bottom:
        print("Flipping rocket so fins are at bottom...")
        obj.rotation_euler = (math.radians(180), 0, 0)
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)

    print(f"Imported and oriented {obj.name}: Length={max(zs)-min(zs):.3f}, Width={max(width_top, width_bottom):.3f}")
    return obj



def read_flight_csv(path):
    rows = []
    with open(path, newline='') as csvfile:
        reader = csv.reader(line for line in csvfile if not line.strip().startswith('#'))
        header = next(reader)
        # header expected: time_seconds,x,y,z,roll_deg,pitch_deg,yaw_deg
        for r in reader:
            if len(r) < 7:
                continue
            t = float(r[0])
            x = float(r[1]); y = float(r[2]); z = float(r[3])
            roll = float(r[4]); pitch = float(r[5]); yaw = float(r[6])
            rows.append((t, x, y, z, roll, pitch, yaw))
    return rows

def apply_animation(obj, flight_rows, fps=FPS, start_frame_offset=START_FRAME_OFFSET):
    obj.animation_data_clear()
    obj.animation_data_create()
    for t, x, y, z, roll_deg, pitch_deg, yaw_deg in flight_rows:
        frame = int(round(t * fps)) + start_frame_offset
        obj.location = (x, y, z)
        # Convert degrees to radians and set rotation_euler order XYZ (roll around X)
        obj.rotation_euler = (math.radians(roll_deg), math.radians(pitch_deg), math.radians(yaw_deg))
        obj.keyframe_insert(data_path="location", frame=frame)
        obj.keyframe_insert(data_path="rotation_euler", frame=frame)
    # Optional: set interpolation to linear so the motion follows the data points exactly
    for fcurve in obj.animation_data.action.fcurves:
        for kp in fcurve.keyframe_points:
            kp.interpolation = 'LINEAR'

def set_scene_fps(fps):
    bpy.context.scene.render.fps = fps

# ----- Main -----
def main():
    print("Clearing scene...")
    clear_scene()
    print(f"Importing OBJ from {OBJ_PATH} ...")
    obj = import_obj(OBJ_PATH)
    print(f"Reading flight data from {CSV_PATH} ...")
    rows = read_flight_csv(CSV_PATH)
    if not rows:
        raise RuntimeError("No flight data rows found.")
    print(f"Applying animation with {len(rows)} keyframes...")
    set_scene_fps(FPS)
    apply_animation(obj, rows, fps=FPS)
    # Move scene start/end frames to cover the animation
    max_time = max(r[0] for r in rows)
    bpy.context.scene.frame_start = 1
    bpy.context.scene.frame_end = int(round(max_time * FPS)) + START_FRAME_OFFSET + 5
    print("Done. Animation created.")

if __name__ == '__main__':
   
    main()

    # Save the generated Blender scene (optional)
    output_blend = os.path.join(os.path.dirname(__file__), "rocket_flight.blend")
    bpy.ops.wm.save_as_mainfile(filepath=output_blend)
    print(f"Saved Blender file to: {output_blend}")

