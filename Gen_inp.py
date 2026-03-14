import os
import ezdxf
import numpy as np
from shapely.geometry import LineString, Point, Polygon
from shapely.affinity import translate
import matplotlib.pyplot as plt
import matplotlib as mpl
import matplotlib.pyplot as plt
from stl.mesh import Mesh

mpl.use("QtAgg")

joinedOutOfTolerance = False
    
def load_dxf_profile(file_path, arc_segments=64):
    """
    Load a DXF and return a LineString of points in connected order.
    Assumes all geometry is part of a single connected path.
    """
    doc = ezdxf.readfile(f"dxfs/{file_path}")
    msp = doc.modelspace()
    
    tol=1e-2

    # Step 1: extract segments as lists of points
    segments = []

    for e in msp:
        pts = []
        if e.dxftype() == 'LWPOLYLINE':
            pts = [(p[0], p[1]) for p in e]
            if e.closed:
                pts.append(pts[0])
            
        elif e.dxftype() == 'LINE':
            pts = [(e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y)]
        
        elif e.dxftype() == 'CIRCLE':
            cx, cy, r = e.dxf.center.x, e.dxf.center.y, e.dxf.radius
            pts = [(cx + r * np.cos(2*np.pi*i/arc_segments),
                    cy + r * np.sin(2*np.pi*i/arc_segments)) for i in range(arc_segments)]
            pts.append(pts[0])
        
        elif e.dxftype() == 'ARC':
            cx, cy, r = e.dxf.center.x, e.dxf.center.y, e.dxf.radius
            start_angle = np.radians(e.dxf.start_angle)
            end_angle = np.radians(e.dxf.end_angle)
            if end_angle < start_angle:
                end_angle += 2*np.pi
            angles = np.linspace(start_angle, end_angle, arc_segments)
            pts = [(cx + r * np.cos(a), cy + r * np.sin(a)) for a in angles]
            
        elif e.dxftype() == 'SPLINE':
            try:
                spline = e.construction_tool()
                spline_pts = spline.approximate(arc_segments)
                pts = [(p[0], p[1]) for p in spline_pts]
            except Exception as ex:
                print(f"Could not convert spline: {ex}")
                continue
        
        elif e.dxftype() == 'ELLIPSE':
            cx, cy = e.dxf.center.x, e.dxf.center.y
            # major and minor axes
            a = e.dxf.major_axis.x**2 + e.dxf.major_axis.y**2
            a = np.sqrt(a)
            b = a * e.dxf.ratio  # minor axis = major * ratio

            # rotation of the ellipse
            angle = np.arctan2(e.dxf.major_axis.y, e.dxf.major_axis.x)
            
            # parameter t goes from start_param to end_param (in radians)
            start_param = e.dxf.start_param
            end_param = e.dxf.end_param
            if end_param < start_param:
                end_param += 2*np.pi
            t = np.linspace(start_param, end_param, arc_segments)
            
            pts = []
            for param in t:
                x = a * np.cos(param)
                y = b * np.sin(param)
                # rotate by ellipse angle
                xr = x * np.cos(angle) - y * np.sin(angle) + cx
                yr = x * np.sin(angle) + y * np.cos(angle) + cy
                pts.append((xr, yr))
        
        else:
            raise ValueError(f"Unrecognized DXF element type: {e.dxftype()}")
        
        if pts:
            segments.append(pts)

    if not segments:
        raise ValueError(f"No usable geometry found in {file_path}")
    
    # Step 2: order segments
    ordered_points = segments.pop(0)
    while segments:
        last_pt = ordered_points[-1]
        for i, seg in enumerate(segments):
            
            if np.allclose(seg[0], last_pt, atol=tol):
                ordered_points.extend(seg[1:])
                segments.pop(i)
                break
            elif np.allclose(seg[-1], last_pt, atol=tol):
                ordered_points.extend(reversed(seg[:-1]))
                segments.pop(i)
                break
        else:
            #if no match within tolerance, join closest of the remaining segments
            mindist = np.inf
            closestSeg = 0
            first = False
            for i, seg in enumerate(segments):
                firstdist = np.sqrt((seg[0][0]-last_pt[0])**2 + (seg[0][1]-last_pt[1])**2)
                lastdist = np.sqrt((seg[-1][0]-last_pt[0])**2 + (seg[-1][1]-last_pt[1])**2)
                if firstdist < mindist:
                    mindist = firstdist
                    closestSeg = i
                    first = True
                if lastdist < mindist:
                    mindist = lastdist
                    closestSeg = i
                    first = False
            if first:
                ordered_points.extend(segments[closestSeg][1:])
                segments.pop(closestSeg)
            else:
                ordered_points.extend(reversed(segments[closestSeg][:-1]))
                segments.pop(closestSeg)
                    
            global joinedOutOfTolerance
            joinedOutOfTolerance = True
    return LineString(ordered_points)

def interpolate_profile(profile: LineString, num_points: int):
    total_length = profile.length
    distances = np.linspace(0, total_length, num_points)
    return [profile.interpolate(d) for d in distances]

def rotate_profile_to_start(profile: LineString, entering_side: str) -> LineString:
    coords = list(profile.coords)

    # Handle closed profiles (e.g., circles)
    is_closed = coords[0] == coords[-1]
    if is_closed:
        coords = coords[:-1]  # remove duplicate end

    # Determine start index
    if entering_side == "left":
        start_idx = min(range(len(coords)), key=lambda i: coords[i][0])
    elif entering_side == "right":
        start_idx = max(range(len(coords)), key=lambda i: coords[i][0])
    elif entering_side == "top":
        start_idx = max(range(len(coords)), key=lambda i: coords[i][1])
    else:
        raise ValueError("Unsupported reference point")

    rotated = coords[start_idx:] + coords[:start_idx]

    if is_closed:
        rotated.append(rotated[0])
    
    return LineString(rotated)

def rotate_profile(profile: LineString, angle=0, invert=False):
    coords = list(profile.coords)
    
    # remove duplicate last point if closed
    if coords[0] == coords[-1]:
        coords = coords[:-1]
    
    # rotate by index
    index = int(angle/360.0 * len(coords)) % len(coords)
    rotated = coords[index:] + coords[:index]
    
    # invert if requested
    if invert:
        rotated = rotated[::-1]

    # close the profile
    rotated.append(rotated[0])
    
    return LineString(rotated)

def compute_center_of_mass(line):
    return line.centroid

def center_profile(profile, type):
    if type == 'left':
        offset = Point(min(profile.coords, key=lambda p: p[0]))
        return translate(profile, xoff=-offset.x, yoff=-offset.y)
    elif type == 'right':
        offset = Point(max(profile.coords, key=lambda p: p[0]))
        return translate(profile, xoff=-offset.x, yoff=-offset.y)
    elif type == 'top':
        offset = Point(max(profile.coords, key=lambda p: p[1]))
        return translate(profile, xoff=-offset.x, yoff=-offset.y)
    elif type == 'bottom':
        offset = Point(min(profile.coords, key=lambda p: p[1]))
        return translate(profile, xoff=-offset.x, yoff=-offset.y)
    elif type == 'center':
        offset = compute_center_of_mass(profile)
        return translate(profile, xoff=-offset.x, yoff=-offset.y)
    elif isinstance(type, tuple):
        return translate(profile, xoff=type[0], yoff=type[1])
    else:
        raise ValueError("center_profile received bad centering type")

def apply_translation(points, dx, dy):
    return [Point(p.x + dx, p.y + dy) if p else None for p in points]

def apply_rotation(profile, theta = 0, axis = (0,0)):
    if axis == 'center':
        axis = np.array([0,0])
        for i in profile:
            axis[0] += i.x
            axis[1] += i.y
        axis[0] /= len(profile)
        axis[1] /= len(profile)
    elif axis == 'left':
        min = Point(min(profile.coords, key=lambda p: p[0]))
        axis = (min.x, min.y)
    elif axis == 'right':
        min = Point(max(profile.coords, key=lambda p: p[0]))
        axis = (min.x, min.y)
    elif axis == 'bottom':
        min = Point(min(profile.coords, key=lambda p: p[1]))
        axis = (min.x, min.y)
    elif axis == 'top':
        min = Point(max(profile.coords, key=lambda p: p[1]))
        axis = (min.x, min.y)
    elif isinstance(axis, tuple):
        axis = axis
    else:
        raise ValueError("apply_rotation received bad axis")
    
    axis_np = np.array([axis[0], axis[1]])
    
    profile_np = np.array([[p.x, p.y] for p in profile])
    
    profile_np -= axis_np
    
    theta *= np.pi/180
    
    R = np.array([[np.cos(theta), -np.sin(theta)],[np.sin(theta), np.cos(theta)]])
    
    profile_np = profile_np @ R.T
    
    profile_np += axis_np
    
    rotated_profile = [Point(xy) for xy in profile_np]
    
    return rotated_profile    

def conical_compensation(front_pts, back_pts, z_front, z_back, bed_thickness=600):
    
    compensated_front = []
    compensated_back = []
    for f, b in zip(front_pts, back_pts):
        if f is None or b is None:
            compensated_front.append(None)
            compensated_back.append(None)
            continue
        dx = b.x - f.x
        dy = b.y - f.y
        dz = z_back - z_front
        factor_front = z_front / dz
        factor_back = (bed_thickness - z_back) / dz
        xf = f.x - dx * factor_front
        yf = f.y - dy * factor_front
        xb = b.x + dx * factor_back
        yb = b.y + dy * factor_back
        compensated_front.append(Point(xf, yf))
        compensated_back.append(Point(xb, yb))
    return compensated_front, compensated_back

def compensate_wire_thickness(profile: LineString, wire_thickness: float, side="out") -> LineString:
    try:
        poly = Polygon(profile.coords)
        distance = wire_thickness / 2
        if side == "in":
            distance = -distance

        buffered = poly.buffer(distance, join_style=2)

        # Return outer or inner ring depending on offset direction
        if distance > 0:
            return LineString(buffered.exterior.coords)
        else:
            # pick the largest interior ring if any
            if buffered.interiors:
                largest = max(buffered.interiors, key=lambda r: Polygon(r).area)
                return LineString(largest.coords)
            else:
                return LineString(buffered.exterior.coords)
    except Exception as e:
        print(f"Offsetting failed: {e}")
        return profile

def generate_gcode(front_pts, back_pts, z_front, z_back, feedrate, entering_side, power):
    power = int(power * 2.55)
    if entering_side == 'left':
        lines = [
            "G21 ; Set units to mm",
            "G90 ; Absolute positioning",
            "G28 X Y U V",
            "G1 X-5 Y10 U-5 V10 F3000",
            f"G1 X-5 Y{front_pts[0].y:.3f} U-5 V{back_pts[0].y:.3f} F{int(feedrate*60)} ; Enter through left side",
            ";@pause",
            f"M106 S{power} ; Turn hotwire ON",
            "G4 S45 ; Wait for wire to heat up",
        ]
        for f, b in zip(front_pts, back_pts):
            if f is None or b is None:
                continue
            lines.append(f"G1 X{f.x:.3f} Y{f.y:.3f} U{b.x:.3f} V{b.y:.3f} F{int(feedrate*60)}")
        lines.append(f"G1 X-5 Y{front_pts[-1].y:.3f} U-5 V{back_pts[-1].y:.3f} F{int(feedrate*60)} ; Exit out the left side")
        lines.append("M107 ; Turn hotwire OFF")
        
    elif entering_side == 'right':
        lines = [
            "G21 ; Set units to mm",
            "G90 ; Absolute positioning",
            "G28 X Y U V",
            "G1 X305 Y10 U305 V10 F3000",
            f"G1 X305 Y{front_pts[0].y:.3f} U305 V{back_pts[0].y:.3f} F{int(feedrate*60)} ; Enter through right side",
            ";@pause",
            f"M106 S{power} ; Turn hotwire ON",
            "G4 S45 ; Wait for wire to heat up",
        ]
        for f, b in zip(front_pts, back_pts):
            if f is None or b is None:
                continue
            lines.append(f"G1 X{f.x:.3f} Y{f.y:.3f} U{b.x:.3f} V{b.y:.3f} F{int(feedrate*60)}")
        lines.append(f"G1 X305 Y{front_pts[-1].y:.3f} U305 V{back_pts[-1].y:.3f} F{int(feedrate*60)} ; Exit out the right side")
        lines.append("M107 ; Turn hotwire OFF")
    
    elif entering_side == 'top':
        lines = [
            "G21 ; Set units to mm",
            "G90 ; Absolute positioning",
            "G28 X Y U V",
            "G1 X150 Y180 U150 V180 F3000",
            f"G1 X{front_pts[0].x:.3f} Y180 U{back_pts[0].x:.3f} V180 F{int(feedrate*60)} ; Enter through top side",
            ";@pause",
            f"M106 S{power} ; Turn hotwire ON",
            "G4 S45 ; Wait for wire to heat up",
        ]
        for f, b in zip(front_pts, back_pts):
            if f is None or b is None:
                continue
            lines.append(f"G1 X{f.x:.3f} Y{f.y:.3f} U{b.x:.3f} V{b.y:.3f} F{int(feedrate*60)}")
        lines.append(f"G1 X{front_pts[-1].x:.3f} Y-5 U{back_pts[-1].x:.3f} V-5 F{int(feedrate*60)} ; Exit out the top side")
        lines.append("M107 ; Turn hotwire OFF")
    return lines

def plot_profile_and_toolpath(profile, original_pts, compensated_pts, sync_p, title):
    x, y = profile.xy
    fig, ax = plt.subplots()
    ax.plot(x, y, label='DXF Profile', linewidth = 0.5)
    px_orig = [p.x for p in original_pts if p]
    py_orig = [p.y for p in original_pts if p]
    px_comp = [p.x for p in compensated_pts if p]
    py_comp = [p.y for p in compensated_pts if p]
    ax.plot(px_orig, py_orig, label='Original Toolpath', linewidth = 0.5)
    ax.plot(px_comp, py_comp, label='Compensated Toolpath', linewidth = 0.5)
    
    for idx, i in enumerate(sync_p):
        p = original_pts[i]
        ax.scatter(p.x, p.y, color='red', s=0.5, zorder = 4)
        ax.text(p.x + 0.25, p.y + 0.25, str(idx), color='blue', fontsize=3, zorder = 5)  # small offset so text doesn't overlap
    #starting point
    p = original_pts[0]
    ax.scatter(p.x, p.y, color='red', s=0.5, zorder = 4)
    ax.text(p.x + 0.5, p.y + 0.5, "start point", color='red', fontsize=5, zorder = 5)
    
    #direction vector
    p1 = original_pts[1]
    vx = p1.x - p.x
    vy = p1.y - p.y
    
    ax.quiver(p.x, p.y, vx, vy, angles='xy', scale_units='xy', scale=0.025, color='red', width = 0.0025)
    ax.text(p.x - 12, p.y + 3, "direction", color='red', fontsize=5, zorder = 5)
    
    ax.set_aspect('equal')
    ax.set_title(title)
    #ax.legend(fontsize=6, loc='upper left')
    plt.grid(True)
    plt.savefig(f"info/{title}.png", dpi=600)
    plt.close()
    
def set_axes_equal(ax):
    """Set 3D plot axes to equal scale."""
    limits = np.array([
        ax.get_xlim3d(),
        ax.get_ylim3d(),
        ax.get_zlim3d(),
    ])
    centers = np.mean(limits, axis=1)
    max_range = np.max(limits[:,1] - limits[:,0]) / 2

    ax.set_xlim3d(centers[0] - max_range, centers[0] + max_range)
    ax.set_ylim3d(centers[1] - max_range, centers[1] + max_range)
    ax.set_zlim3d(centers[2] - max_range, centers[2] + max_range)

def plot_3d_toolpaths(front_pts, back_pts, z_front, z_back, linewidth = 0.05, show_3d = True):
    plt.close('all')
    fig = plt.figure()
    ax = fig.add_subplot(111, projection='3d')
    for f, b in zip(front_pts, back_pts):
        if f and b:
            ax.plot([f.x, b.x], [f.y, b.y], [z_back, z_front], 'r-', linewidth = linewidth)
    ax.set_title("3D Toolpath Visualization")
    ax.set_xlabel("X")
    ax.set_ylabel("Y")
    ax.set_zlabel("Z")
    ax.view_init(elev=45, azim=45, roll=120)
    set_axes_equal(ax) 
    plt.savefig("info/3D toolpath.png", dpi=600)
    if show_3d:
        plt.show()

def find_sync_points(contour, angle_tol = 30):
    np_contour = np.array([[p.x, p.y] for p in contour])
    angle_tol_rad = angle_tol * np.pi/180
    sync_points = []
    i = 0
    while i < len(np_contour)-1:
        v1 = np_contour[i]-np_contour[i-1]
        v2 = np_contour[i+1]-np_contour[i]
        theta1 = np.atan2(v1[1], v1[0])
        theta2 = np.atan2(v2[1], v2[0])
        dtheta = np.arctan2(np.sin(theta2 - theta1), np.cos(theta2 - theta1))
        d = np.sqrt((v1[0]-v2[0])**2+(v1[1]-v2[1])**2)
        if abs(dtheta) > angle_tol_rad and d > 1e-6:
           sync_points.append(i)
           skip = 3
           if i < len(np_contour) - 1  - skip:
                i += skip # skip a few points to avoid double counting on weird edges
        i += 1
        
    return sync_points

def pair_sync_points(points1, points2, contour1, contour2, dist_thresh=20):
    
    #if at least one ontour has no sync points, skip pairing
    if len(points1) == 0 or len(points2) == 0:
        return []
    
    pairs = []
    
    clustered_points1 = [[points1[0]]]
    clustered_points2 = [[points2[0]]]
    
    #fill in clustered_points1 and 2
    
    curr_cluster = 0
    #loop over each element in points1
    for i in range(1, len(points1)):
        add_to_cluster = True
        
        #compare new point to points in current cluster
        for j in range(len(clustered_points1[curr_cluster])):
            x_ref = contour1[clustered_points1[curr_cluster][j]].x
            y_ref = contour1[clustered_points1[curr_cluster][j]].y
            
            x_new = contour1[points1[i]].x
            y_new = contour1[points1[i]].y
            
            dist = np.sqrt((x_new-x_ref)**2 + (y_new-y_ref)**2)
            
            #if distance between new point and point in cluster is larger than threshhold, exit the for loop
            if dist > dist_thresh:
                add_to_cluster = False
                break
        
        #if new point is close enough to all points in cluster, add to current cluster
        if add_to_cluster:
            clustered_points1[curr_cluster].append(points1[i])
            
        #if not, create new cluster with current point
        else:
            clustered_points1.append([points1[i]])
            curr_cluster += 1
    
    curr_cluster = 0
    #same but for points2
    for i in range(1, len(points2)):
        add_to_cluster = True
        
        for j in range(len(clustered_points2[curr_cluster])):
            x_ref = contour2[clustered_points2[curr_cluster][j]].x
            y_ref = contour2[clustered_points2[curr_cluster][j]].y
            
            x_new = contour2[points2[i]].x
            y_new = contour2[points2[i]].y
            
            dist = np.sqrt((x_new-x_ref)**2 + (y_new-y_ref)**2)
            
            if dist > dist_thresh:
                add_to_cluster = False
                break
        
        if add_to_cluster:
            clustered_points2[curr_cluster].append(points2[i])
            
        else:
            clustered_points2.append([points2[i]])
            curr_cluster += 1
    
    
    cluster_pairs = []
    
    n, m = len(clustered_points1), len(clustered_points2)

    #DP table for LCS lengths
    dp = [[0]*(m+1) for _ in range(n+1)]

    # Fill DP table
    for i in range(1, n+1):
        for j in range(1, m+1):
            if len(clustered_points1[i-1]) == len(clustered_points2[j-1]):
                dp[i][j] = dp[i-1][j-1] + 1
            else:
                dp[i][j] = max(dp[i-1][j], dp[i][j-1])

    #backtrack to recover pairs
    i, j = n, m

    while i > 0 and j > 0:
        if len(clustered_points1[i-1]) == len(clustered_points2[j-1]):
            cluster_pairs.append((i-1, j-1))
            i -= 1
            j -= 1
        else:
            #move in the direction of the larger DP value
            if dp[i-1][j] >= dp[i][j-1]:
                i -= 1
            else:
                j -= 1
    
    cluster_pairs.reverse()
    
    #correction algorithm to choose closest pairs when solutions are degenerate
    
    #shift front section by the average connection vector between clusters to help with pairing
    avg_dx = 0
    avg_dy = 0
    
    for i in range(len(cluster_pairs)):
        CoM1 = [0,0]
        CoM2 = [0,0]
        
        for j in clustered_points1[cluster_pairs[i][0]]:
            CoM1[0] += contour1[j].x
            CoM1[1] += contour1[j].y 
        CoM1[0] /= len(clustered_points1[cluster_pairs[i][0]])
        CoM1[1] /= len(clustered_points1[cluster_pairs[i][0]])
        
        for j in clustered_points2[cluster_pairs[i][1]]:
            CoM2[0] += contour2[j].x
            CoM2[1] += contour2[j].y 
        
        CoM2[0] /= len(clustered_points2[cluster_pairs[i][1]])
        CoM2[1] /= len(clustered_points2[cluster_pairs[i][1]])
        
        avg_dx += CoM2[0] - CoM1[0]
        avg_dy += CoM2[1] - CoM1[1]
    
    avg_dx /= len(cluster_pairs)
    avg_dy /= len(cluster_pairs)

    for i in range(len(cluster_pairs)):
        
        degenerate_entries1 = []
        degenerate_entries2 = []
            
        #fill in degenerate_entries1
        
        idx = cluster_pairs[i][0]
        #find first entry of consecutive entries with same length in clustered_points1
        while idx >= 0 and len(clustered_points2[cluster_pairs[i][1]]) == len(clustered_points1[idx]):
            idx -= 1
        idx += 1
        
        #run through all consecutive entries with same length in clustered_points1
        while idx < len(clustered_points1) and len(clustered_points2[cluster_pairs[i][1]]) == len(clustered_points1[idx]):
            degenerate_entries1.append(idx)
            idx += 1
        
        #fill in degenerate_entries2
        
        idx = cluster_pairs[i][1]
        #find first entry of consecutive entries with same length in clustered_points2
        while idx >= 0 and len(clustered_points1[cluster_pairs[i][0]]) == len(clustered_points2[idx]):    
            idx -= 1
        idx += 1
        
        #run through all consecutive entries with same length in clustered_points2
        while idx < len(clustered_points2) and len(clustered_points1[cluster_pairs[i][0]]) == len(clustered_points2[idx]):
            degenerate_entries2.append(idx)
            idx += 1
        
        #Compare the distances between all degenerate entry pairs and choose the closest pair if there are multiple degenerate combinations
        ld1 = len(degenerate_entries1)
        ld2 = len(degenerate_entries2)
        if (ld1 != 1 or ld2 != 1) and ld1 != ld2:
            
            degenerate_solution = []
            
            #[num of matches, total distance, best action at current position]
            dp1 = [[[0,0, ""] for _ in range(ld2+1)] for _ in range(ld1+1)]
            
            #build dp table
            for j in range(1, ld1+1):
                
                #compute center of mass of first cluster
                CoM1 = [0,0]
                for l in clustered_points1[degenerate_entries1[j-1]]:
                    CoM1[0] += contour1[l].x
                    CoM1[1] += contour1[l].y
                CoM1[0] /= len(clustered_points1[degenerate_entries1[j-1]])
                CoM1[1] /= len(clustered_points1[degenerate_entries1[j-1]])
                
                for k in range(1, ld2+1):
                    
                    #compute center of mass of second cluster
                    CoM2 = [0,0]
                    for m in clustered_points2[degenerate_entries2[k-1]]:
                        CoM2[0] += contour2[m].x
                        CoM2[1] += contour2[m].y
                    CoM2[0] /= len(clustered_points2[degenerate_entries2[k-1]])
                    CoM2[1] /= len(clustered_points2[degenerate_entries2[k-1]])
                    
                    #get distance between clusters with front section shifted by average pairing vector
                    dist = np.sqrt((CoM2[0]-CoM1[0]-avg_dx)**2 + (CoM2[1]-CoM1[1]-avg_dy)**2)
                    
                    best = dp1[j-1][k].copy()
                    bt = "J"
                    
                    candidate = dp1[j][k-1].copy()
                    
                    #conditions: Maximize number of pairings first and then minimize total distance between clusters
                    
                    #check if skipping k is better than skipping j
                    if candidate[0] > best[0] or (candidate[0] == best[0] and candidate[1] < best[1]):
                        best = candidate.copy()
                        bt = "K"
                    
                    candidate = [dp1[j-1][k-1][0] + 1, dp1[j-1][k-1][1] + dist, "M"].copy()
                    
                    #check if pairing is better than current best
                    if candidate[0] > best[0] or (candidate[0] == best[0] and candidate[1] < best[1]):
                        best = candidate.copy()
                        bt = "M"
                        
                    dp1[j][k] = best.copy()
                    dp1[j][k][2] = bt
            
            #backtrack through best solution
            j,k = ld1, ld2
            while j > 0 and k > 0:
                step = dp1[j][k][2]
                if step == "J":
                    j -= 1
                elif step == "K":
                    k -= 1
                else:
                    j -= 1
                    k -= 1
                    degenerate_solution.append([j,k])
            degenerate_solution.reverse()
            
            #contains actual indices
            degenerate_solution_actual = []
            
            for m in range(len(degenerate_solution)):
                degenerate_solution_actual.append((degenerate_entries1[degenerate_solution[m][0]],degenerate_entries2[degenerate_solution[m][1]]))
    
            #insert the degenerate solutions into cluster_pairs at the correct position      
            cluster_pairs[i:i+len(degenerate_solution_actual)] = degenerate_solution_actual
            i += len(degenerate_solution)-1
    
    #get entire pairs array from cluster pairs
    for i in cluster_pairs:
        cluster1 = i[0]
        cluster2 = i[1]
        if len(clustered_points1[cluster1]) == len(clustered_points2[cluster2]):
            for j, k in zip(clustered_points1[cluster1], clustered_points2[cluster2]):
                pairs.append((j,k))
    
    return pairs
    
def sync_toolpaths(contour1, contour2, synch_pairs):
    if len(synch_pairs) == 0:
        return contour1, contour2
    
    # include start and end as sync points
    n1 = len(contour1)
    n2 = len(contour2)
    sp1, sp2 = zip(*synch_pairs)
    
    sp1 = list(sp1)
    sp2 = list(sp2)
    
    #add first and last points as sync points if not already there
    if sp1[0] != 0:
        sp1 = [0] + list(sp1)
    if sp1[-1] != n1-1:
        sp1 = list(sp1) + [n1-1]
    if sp2[0] != 0:
        sp2 = [0] + list(sp2)
    if sp2[-1] != n2-1:
        sp2 = list(sp2) + [n2-1]

    synced1 = []
    synced2 = []

    # loop over each segment
    for i in range(len(sp1) - 1):
        seg1 = contour1[sp1[i]:sp1[i+1]+1]  # include end point
        seg2 = contour2[sp2[i]:sp2[i+1]+1]

        # number of points in each segment
        n_seg1 = len(seg1)
        n_seg2 = len(seg2)

        # target number of points
        n_target = max(n_seg1, n_seg2)

        if sp1[i] >= sp1[i+1] or sp2[i] >= sp2[i+1]:
            print(f"⚠️ Skipping degenerate sync segment {i}: sp1={sp1[i]}, sp1_next={sp1[i+1]}, sp2={sp2[i]}, sp2_next={sp2[i+1]}")
            print("check synch point pairing")
            continue

        seg1 = contour1[sp1[i]:sp1[i+1]+1]
        seg2 = contour2[sp2[i]:sp2[i+1]+1]

        # interpolate segments to n_target points
        def interp_segment(seg, n):
            if len(seg) == 1:
                # Only one point — repeat it n times
                return [seg[0]] * n

            line = LineString([(p.x, p.y) for p in seg])

            # Handle zero-length or invalid lines
            if not line.is_valid or line.length == 0:
                # Just repeat the first point
                return [seg[0]] * n

            distances = np.linspace(0, line.length, n)
            interp = [line.interpolate(d) for d in distances]
            return interp

        synced1.extend(interp_segment(seg1, n_target)[:-1])  # exclude last point to avoid duplicates
        synced2.extend(interp_segment(seg2, n_target)[:-1])

    # add last point
    synced1.append(contour1[-1])
    synced2.append(contour2[-1])

    return synced1, synced2

def ground_toolpath(contour1, contour2,  grounding):
    if grounding:
        xsf = [p.x for p in contour1]
        ysf = [p.y for p in contour1]

        x_offsetf = min(xsf)
        y_offsetf = min(ysf)
        
        xsb = [p.x for p in contour2]
        ysb = [p.y for p in contour2]

        x_offsetb = min(xsb)
        y_offsetb = min(ysb)
        
        x_offset = min(x_offsetf, x_offsetb)
        y_offset = min(y_offsetf, y_offsetb)

        contour1 = [Point(p.x - x_offset, p.y - y_offset) for p in contour1]
        contour2 = [Point(p.x - x_offset, p.y - y_offset) for p in contour2]

    return contour1, contour2

def write_info(front_toolpath, back_toolpath, foam_thickness, synch_point_pairs):
    
    minxf = min(p.x for p in front_toolpath)
    maxxf = max(p.x for p in front_toolpath)
    maxyf = max(p.y for p in front_toolpath)
    
    minxb = min(p.x for p in back_toolpath)
    maxxb = max(p.x for p in back_toolpath)
    maxyb = max(p.y for p in back_toolpath)
    
    width = abs(max(maxxf, maxxb) - min(minxf, minxb))
    height = max(maxyf, maxyb)
    
    center = 0.5*(max(maxxb, maxxf)+min(minxb, minxf))
    
    global joinedOutOfTolerance
    
    with open("info/job info.txt", "w") as f:
        f.write("Foam block dimensions:\n")
        f.write(f"  length: {foam_thickness} mm\n")
        f.write(f"  min width: {np.floor(width+10)} mm\n")
        f.write(f"  min height: {np.floor(height+36)} mm\n")
        f.write(f"  center position: {np.floor(center)} mm\n")
        f.write(f"\nsynch point pairs:\n    {synch_point_pairs} \n")
        f.write("\n")
        f.write("Warnings:\n")
        if joinedOutOfTolerance:
            f.write("-Discontinuous DXF, joined closest segments. Check parsed DXFs (blue) thorougly\n")
            joinedOutOfTolerance = False

def export_stl_from_toolpaths(front_pts, back_pts, bed_thickness = 500, part_thickness = 300, file_path="info/foam_shape.stl"):
    
    if len(front_pts) != len(back_pts):
        raise ValueError("Front and back toolpaths must have the same length")

    faces = []
    z_front = 0
    z_back = bed_thickness
    
    z_front_part = (bed_thickness - part_thickness)/2.0
    z_back_part = (bed_thickness + part_thickness)/2.0
    
    n = len(front_pts)
    for i in range(n - 1):
        f1, f2 = front_pts[i], front_pts[i + 1]
        b1, b2 = back_pts[i], back_pts[i + 1]
        if None in (f1, f2, b1, b2):
            continue
        
        # Convert to 3D coordinates
        f1_3d = np.array([f1.x, f1.y, z_front])
        f2_3d = np.array([f2.x, f2.y, z_front])
        b1_3d = np.array([b1.x, b1.y, z_back])
        b2_3d = np.array([b2.x, b2.y, z_back])

        # Two triangles per quad
        faces.append([f1_3d, f2_3d, b1_3d])
        faces.append([b1_3d, f2_3d, b2_3d])


    def slice_quad(f1, f2, b1, b2, z_min, z_max):
        # Compute intersection points at z_min
        f1_min = f1 + (b1 - f1) * ((z_min - f1[2]) / (b1[2] - f1[2]))
        f2_min = f2 + (b2 - f2) * ((z_min - f2[2]) / (b2[2] - f2[2]))
        # Compute intersection points at z_max
        f1_max = f1 + (b1 - f1) * ((z_max - f1[2]) / (b1[2] - f1[2]))
        f2_max = f2 + (b2 - f2) * ((z_max - f2[2]) / (b2[2] - f2[2]))

        # Two triangles for the slice section
        tri1 = np.array([f1_min, f2_min, f1_max])
        tri2 = np.array([f1_max, f2_min, f2_max])
        return [tri1, tri2]
    
    clipped_faces = []
    for i in range(n-1):
        f1 = np.array([front_pts[i].x, front_pts[i].y, z_front])
        f2 = np.array([front_pts[i+1].x, front_pts[i+1].y, z_front])
        b1 = np.array([back_pts[i].x, back_pts[i].y, z_back])
        b2 = np.array([back_pts[i+1].x, back_pts[i+1].y, z_back])
        
        clipped_faces.extend(slice_quad(f1, f2, b1, b2, z_front_part, z_back_part))


    # Convert to numpy array for STL
    data = np.zeros(len(clipped_faces), dtype=Mesh.dtype)
    for i, tri in enumerate(clipped_faces):
        data["vectors"][i] = tri

    foam_mesh = Mesh(data)
    foam_mesh.save(file_path)
    foam_mesh.save(os.path.expanduser("~/Desktop/foam_slice.stl"))
    print(f"STL slice saved: {file_path}")

def generate_gcode_3d(front_dxf, back_dxf, thickness_mm, bed_thickness_mm=586, bed_width_mm = 300, bed_height_mm = 185, front_offset=(0, 0), back_offset=(0, 0),
                      front_rotation = 0, back_rotation = 0, rotation_pointf = 'center', rotation_pointb = 'center', 
                      feedrate=20, num_points = 1000, centering_type_front = 'center', centering_type_back = 'center', entering_side='left', 
                      power=100, wire_thickness=1, auto_syncing = True, manual_sync_p = [], show_3d = True, generate_stl = True, max_XYUV_dist=140,
                      anglef = 0, angleb = 0, invertf = False, invertb = False, angle_tol = 30, dist_thresh = 10, grounding = True, check_bounds = True,
                      identical_sections = False):

    target = os.getcwd()
    if os.getcwd() != target:
        os.chdir(target)
    
    #calculations
    z_center = bed_thickness_mm / 2.0
    z_front = z_center - (thickness_mm / 2.0)
    z_back = z_center + (thickness_mm / 2.0)
    
    #load the dxfs as arrays of points in order of connectivity
    front_raw = load_dxf_profile(front_dxf)
    back_raw = load_dxf_profile(back_dxf)

    #rotate point arrays until both have the same starting points
    front_centered = rotate_profile_to_start(front_raw, entering_side=entering_side) 
    back_centered = rotate_profile_to_start(back_raw, entering_side=entering_side)
    
    #offset the toolpath to compensate the thickness of the wire
    front_compensated = compensate_wire_thickness(front_centered, wire_thickness)
    back_compensated = compensate_wire_thickness(back_centered, wire_thickness)
    
    #add extra user specfied rotation and optionally invert
    front_compensated = rotate_profile(front_compensated, angle = anglef, invert = invertf)
    back_compensated = rotate_profile(back_compensated, angle = angleb, invert = invertb)
    
    #set desired point to be the origin of each dxf
    front_compensated = center_profile(front_compensated, centering_type_front)
    back_compensated = center_profile(back_compensated, centering_type_back)
    
    #interpolate to set number of points
    inter_f = interpolate_profile(front_compensated, num_points=num_points)
    inter_b = interpolate_profile(back_compensated, num_points=num_points)
    
    #translate and rotate profile to desired position
    inter_f = apply_translation(inter_f, *front_offset)
    inter_b = apply_translation(inter_b, *back_offset)
    
    inter_f = apply_rotation(inter_f, front_rotation, rotation_pointf)
    inter_b = apply_rotation(inter_b, back_rotation, rotation_pointb)
    
    if not identical_sections:
        #mark sharp corners as syncronization points
        sync_points_f = find_sync_points(inter_f, angle_tol=angle_tol)
        sync_points_b = find_sync_points(inter_b, angle_tol=angle_tol)
        
        #pair up best fitting sync points
        if auto_syncing:
            paired_sync_points = pair_sync_points(sync_points_f, sync_points_b, inter_f, inter_b, dist_thresh = dist_thresh)
        elif manual_sync_p is not None:
            assert len(manual_sync_p) <= min(len(sync_points_b), len(sync_points_f)), "manual sync array contains too many sync points!"
            manual_sync_points = []
            for i in manual_sync_p:
                manual_sync_points.append((sync_points_f[i[0]], sync_points_b[i[1]]))
            paired_sync_points = manual_sync_points
        else:
            paired_sync_points = []
        
        #sync up toolpaths
        synced_f, synced_b = sync_toolpaths(inter_f, inter_b, paired_sync_points)
    else:
        synced_f = inter_f
        synced_b = inter_b

    #perform conical compensation
    compensated_f, compensated_b = conical_compensation(synced_f, synced_b, z_front, z_back, bed_thickness_mm)
    
    #optionally move cut to bottom left to save material
    compensated_f, compensated_b = ground_toolpath(compensated_f, compensated_b, grounding)
    
    #plot results
    plot_profile_and_toolpath(front_centered, inter_f, compensated_f, sync_points_f, "Front DXF and Toolpath")
    plot_profile_and_toolpath(back_centered, inter_b, compensated_b, sync_points_b, "Back DXF and Toolpath")

    plot_3d_toolpaths(synced_f, synced_b, z_front, z_back, 50/num_points, show_3d)
    
    #check that toolpath is inside machine bounds
    if check_bounds:
        for f, b in zip(compensated_f, compensated_b):
            dist = np.sqrt((f.x - b.x) ** 2 + (f.y - b.y) ** 2)
            assert max_XYUV_dist >= dist, f"front and back carriage too far apart ({dist} > {max_XYUV_dist})!"
            assert f.x >= 0 and f.x <=bed_width_mm and f.y >= 0 and f.y <= bed_height_mm, f"Front points out of bounds ({f.x}, {f.y})!"
            assert b.x >= 0 and b.x <= bed_width_mm and b.y >= 0 and b.y <= bed_height_mm, f"Back points out of bounds ({b.x}, {b.y})!"
    #generate the gcode
    gcode = generate_gcode(compensated_f, compensated_b, z_front, z_back, feedrate=feedrate, entering_side=entering_side, power=power)
    
    write_info(synced_f, synced_b, thickness_mm, paired_sync_points)

    with open("gcode/foamcut.gcode", "w") as f:
        f.write("\n".join(gcode))
        
    with open(os.path.expanduser("~/Desktop/foamcut.gcode"), "w") as f:
        f.write("\n".join(gcode))
        
    if generate_stl:
        export_stl_from_toolpaths(compensated_f, compensated_b, part_thickness = thickness_mm, bed_thickness = bed_thickness_mm)
    