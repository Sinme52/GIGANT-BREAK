import bpy,glob,numpy as np
for f in glob.glob('v/*_pos.exr'):
    i=bpy.data.images.load(__import__('os').path.abspath(f)); i.colorspace_settings.name='Non-Color'; w,h=i.size; a=np.empty(w*h*4,np.float32); i.pixels.foreach_get(a); np.save(f[:-4]+'.npy',a.reshape(h,w,4)[::-1])
