"""Read Dom's body, bind pose and waiting marker from the supplied PC build."""
import struct

import numpy as np
from scipy.spatial.transform import Rotation

import gears
import marcus

PACKAGE = 'COG/COG_Soldiers/COG_Dom.upk'
HASH = 'cd75e7103f0960b88a87685a8c9d9e29e0687e4e4175951ea07e612e5d31c639'
SCRIPT = 'Maps/SP_Prison/SP_Prison_S01_Scripting.war'
SCRIPT_HASH = '12357db974633c74d8151562d4924375c9ef0c14bf0f776afa583e79a1ce6967'


def marker():
    """S01 time2Go. AIMoveToActor targets Dom, destination 62, look at player."""
    from prison_ue3 import unpack, word
    data = unpack(marcus.package(SCRIPT, SCRIPT_HASH))
    # Follow SeqVar_Object 198 to PathNode 62. AISetFocus uses SeqVar_Marcus 192.
    links = [word(data, p+28) for p in (136717,137024,137336,138467,138774)]
    if links != [187,198,200,187,192] or word(data,171947+28) != 62:
        raise ValueError('Unexpected Dom movement in S01')
    x,y,_ = struct.unpack_from('<3f',data,99928+412+32)
    # A navigation point sits above ground. Anchor the feet to the threshold.
    return (128-x, 0., y-1040)


def source():
    gears.require_game()
    data = marcus.package(PACKAGE,HASH)
    start = 3071254  # COG_Dom_CamSkel, first section of the highest LOD
    def field(offset, count, dtype):
        return np.ndarray((7533,count),dtype,data,start+949973+offset,
                          (40,np.dtype(dtype).itemsize))
    pos,uv = field(0,3,'<f'),field(24,2,'<f')
    palette = np.frombuffer(data,'<u2',68,start+468886)
    bones = palette[field(32,4,'B')]
    weights = field(36,4,'B')
    faces = np.frombuffer(data,'<u2',12244*3,start+13140).reshape(-1,3)[:,::-1].copy()
    if faces.max()>=len(pos) or not np.all(weights.sum(1)==255):
        raise ValueError('Invalid Dom skin')
    # CamSkel bone names and hierarchy match the shared COG animation set.
    # Rest transforms differ, especially in the face, so use Dom's own bind.
    rows = [struct.unpack_from('<iii7f2i',data,start+7848+68+i*48)
            for i in range(marcus.BONES)]
    parents,tracks,_,_ = marcus.skeleton(marcus.package())
    if parents != [b[-1] for b in rows] or palette.max()>=len(rows):
        raise ValueError('Incompatible Dom skeleton')
    bind = np.array([b[7:10] for b in rows])
    rotation = Rotation.from_quat([b[3:7] for b in rows]).as_matrix()
    pixels = gears.decode_texture(data,19495917,2048,2048,True,'COG_DOM_UV_MERGE_DiffuseMap')
    return pos,faces,uv,bones,weights,(parents,tracks,bind,rotation),np.asarray(pixels)[:,:,:3]


def idle(rig):
    # No forced AnimSequence on the S01 focus action. Use the original COG
    # AR_Idle_Ready loop, retargeted to Dom's CamSkel.
    return marcus.animate(marcus.package(),rig,marcus.CLIPS[0])
