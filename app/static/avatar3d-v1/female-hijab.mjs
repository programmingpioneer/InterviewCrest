/* Full Clothes Hijab Ensemble by SN E KY (CC BY 4.0), fitted to the original female rig. See ENSEMBLE-LICENSE.txt and PROVENANCE.txt. */
export function addFemaleHijab(THREE,obj,head,forward,gltf){
 const neck=obj.getObjectByName('Bip01_Neck'),chest=obj.getObjectByName('Bip01_Spine2'),left=obj.getObjectByName('Bip01_L_Clavicle'),right=obj.getObjectByName('Bip01_R_Clavicle');
 obj.updateMatrixWorld(true);
 const origin=head.getWorldPosition(new THREE.Vector3()),up=new THREE.Vector3(0,1,0),side=up.clone().cross(forward).normalize(),inverse=obj.matrixWorld.clone().invert();
 if(!head||!neck||!chest||!left||!right)throw Error('female garment rig');
 let mesh;gltf.scene.traverse(n=>{if(n.isMesh)mesh=n});if(!mesh)throw Error('female garment mesh');
 const geo=mesh.geometry,p=geo.attributes.position,indices=[],weights=[];
 for(let i=0;i<p.count;i++){
  const sx=p.getX(i),h=p.getY(i),d=p.getZ(i);
  const top=Math.max(0,Math.min(1,(h-1.64)/.12)); const x=sx*(.89+.10*top),y=(h-1.685)*.89+.055*top,z=d*(d<0?1.60:1.02)+.010+Math.max(0,1.65-h)*.22;
  const pos=origin.clone().addScaledVector(side,x).addScaledVector(up,y).addScaledVector(forward,z).applyMatrix4(inverse);p.setXYZ(i,pos.x,pos.y,pos.z);
  const a=Math.max(0,Math.min(1,(h-1.56)/.12)),b=(1-a)*Math.max(0,Math.min(1,(h-1.49)/.12))*.7,s=(1-a-b)*.35*Math.min(1,Math.abs(x)/.12);
  indices.push(0,1,2,x>=0?3:4);weights.push(a,b,1-a-b-s,s);
 }
 geo.setAttribute('skinIndex',new THREE.Uint16BufferAttribute(indices,4));geo.setAttribute('skinWeight',new THREE.Float32BufferAttribute(weights,4));geo.computeVertexNormals();geo.computeBoundingSphere();
 const garment=new THREE.SkinnedMesh(geo,mesh.material);garment.name='IC_Female_Hijab_Ensemble';garment.frustumCulled=false;obj.add(garment);obj.updateMatrixWorld(true);garment.bind(new THREE.Skeleton([head,neck,chest,left,right]),garment.matrixWorld);return garment;
}
