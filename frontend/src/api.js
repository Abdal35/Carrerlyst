const csrf=()=>decodeURIComponent(document.cookie.split('; ').find(x=>x.startsWith('csrftoken='))?.split('=')[1]||'');
export async function api(path,{method='GET',data,form}={}){
 const response=await fetch('/api/'+path,{method,credentials:'same-origin',headers:{...(form?{}:{'Content-Type':'application/json'}),...(method!=='GET'?{'X-CSRFToken':csrf()}:{})},body:form|| (data!==undefined?JSON.stringify(data):undefined)});
 const output=await response.json().catch(()=>({error:'Server returned an unexpected response.'}));
 if(!response.ok)throw Error(output.error||'Request failed.');return output;
}
export async function photoFile(file){
 if(!file||file.size>12*1024*1024)throw Error('Choose a photo under 12 MB.');
 const url=URL.createObjectURL(file);try{const im=new Image();im.src=url;await im.decode();const c=document.createElement('canvas');c.width=c.height=320;const ctx=c.getContext('2d'),s=Math.min(im.naturalWidth,im.naturalHeight);ctx.fillStyle='#fff';ctx.fillRect(0,0,320,320);ctx.drawImage(im,(im.naturalWidth-s)/2,(im.naturalHeight-s)/2,s,s,0,0,320,320);return c.toDataURL('image/jpeg',.82)}finally{URL.revokeObjectURL(url)}
}
