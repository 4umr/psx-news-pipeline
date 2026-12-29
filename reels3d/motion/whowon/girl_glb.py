import sys; sys.path.insert(0,'/home/user/psx-news-pipeline/out/characters')
import bpy, cast as C
C.clear(); r=C.girl(); bpy.context.view_layer.update()
# blush: from shader nodes to vertex colours, which glTF keeps
def blush(o,q0=.62):
    me=o.data; m=o.material_slots[0].material; nt=m.node_tree; bs=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED'); base=tuple(bs.inputs['Base Color'].default_value)[:3]
    at=me.color_attributes.new('Col','FLOAT_COLOR','POINT')
    for v,c in zip(me.vertices,at.data):
        k=0
        for q in(-1,1):
            d=((v.co.x-q*.345)**2+(v.co.y+.455)**2+(v.co.z+.205)**2)**.5; x=max(0,min(1,1-d/.20)); k=max(k,x*x*(3-2*x)*q0)
        c.color=tuple(b*(1-k)+t*k for b,t in zip(base,(.86,.25,.20)))+(1,)
    for n in list(nt.nodes):
        if n.type not in('BSDF_PRINCIPLED','OUTPUT_MATERIAL'): nt.nodes.remove(n)
    a=nt.nodes.new('ShaderNodeVertexColor'); a.layer_name='Col'; nt.links.new(a.outputs['Color'],bs.inputs['Base Color'])
head=next(o for o in bpy.data.objects if o.name.split('.')[0]=='head'); blush(head)
for m in bpy.data.materials:
    if m.node_tree:
        for n in m.node_tree.nodes:
            if n.type=='BSDF_PRINCIPLED' and any(l.to_node==n for l in m.node_tree.links) : print('linked',m.name)
print(len(bpy.data.objects),[o.name for o in bpy.data.objects if o.parent==r['head']])
bpy.ops.export_scene.gltf(filepath=sys.argv[-1],export_apply=True,export_yup=True,use_renderable=True)
