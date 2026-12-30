/* Subtle material-only refinement of the original Rocketbox head atlases.
   No albedo editing, face geometry changes, added people, or external assets. */
const clamp=(n,min,max)=>Math.max(min,Math.min(max,n));
const hash=n=>{n=Math.imul(n^0x45d9f3b,0x45d9f3b);return(n^(n>>>16))>>>0};
export function skinPixel(u,v,albedo,normal,seed){
 const [r,g,b]=albedo;
 const central=1-((u-.5)/.225)**2-((v-.71)/.21)**2;
 const mask=clamp(central*3,0,1)*clamp((r-95)/50,0,1)*clamp((r-g-8)/18,0,1)*clamp((g-b-5)/15,0,1);
 const h=hash(seed),dx=((h&7)-3.5)*mask,dy=(((h>>>3)&7)-3.5)*mask;
 const glossyEye=((u-.265)/.066)**2+((v-.077)/.085)**2<1;
 const roughness=glossyEye?.48:clamp(.82+(((h>>>7)&15)-7.5)*.006*mask,.73,.87);
 return {normal:[clamp(Math.round(normal[0]+dx),0,255),clamp(Math.round(normal[1]+dy),0,255),normal[2]],roughness};
}
export function refineHeadMaterial(THREE,mat,high){
 if(!high||!mat.map?.image||!mat.normalMap?.image)return [];
 const original=mat.normalMap;
 function makeCanvas(){const c=document.createElement("canvas");c.width=c.height=1024;return c}
 function newTexture(canvas,source){const texture=new THREE.CanvasTexture(canvas);texture.flipY=source.flipY;texture.wrapS=source.wrapS;texture.wrapT=source.wrapT;texture.colorSpace=source.colorSpace;return texture}
 let detail=null,rough=null;
 try{
  const albedo=makeCanvas(),normal=makeCanvas(),surface=makeCanvas(),a=albedo.getContext("2d",{willReadFrequently:true}),n=normal.getContext("2d",{willReadFrequently:true}),r=surface.getContext("2d");
  if(!a||!n||!r)return [];
  a.drawImage(mat.map.image,0,0,1024,1024);n.drawImage(original.image,0,0,1024,1024);
  const pixels=a.getImageData(0,0,1024,1024).data,normalData=n.getImageData(0,0,1024,1024),roughData=r.createImageData(1024,1024);
  for(let y=0;y<1024;y++)for(let x=0;x<1024;x++){
   const i=(y*1024+x)*4,u=x/1023,v=y/1023;
   let shade=209;
   if((u>.26&&u<.74&&v>.47&&v<.93)||(u>.18&&u<.35&&v<.17)){
    const sample=skinPixel(u,v,[pixels[i],pixels[i+1],pixels[i+2]],[normalData.data[i],normalData.data[i+1],normalData.data[i+2]],i);
    normalData.data[i]=sample.normal[0];normalData.data[i+1]=sample.normal[1];shade=Math.round(sample.roughness*255);
   }
   roughData.data[i]=roughData.data[i+1]=roughData.data[i+2]=shade;roughData.data[i+3]=255;
  }
  n.putImageData(normalData,0,0);r.putImageData(roughData,0,0);
  detail=newTexture(normal,original);rough=newTexture(surface,original);
  mat.normalMap=detail;mat.roughnessMap=rough;mat.roughness=1;
  // Original texture is retained until avatar disposal: it may be shared.
  return [original];
 }catch{detail?.dispose();rough?.dispose();return []}
}
