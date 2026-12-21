const root=document.getElementById('report')
function add(node,tag,text){
 const child=document.createElement(tag)
 child.textContent=text??'—'
 node.append(child)
 return child
}
async function read(){
 const response=await fetch('/api/v1/owner')
 if(!response.ok)throw Error()
 const data=await response.json()
 root.replaceChildren()
 for(const [name,items] of Object.entries({runtime:data.runtime,...data})){
   const section=add(root,'section','')
   add(section,'h2',name)
   const rows=Array.isArray(items)?items:Object.entries(items).map(([metric,value])=>({metric,value}))
   if(!rows.length){add(section,'p','No records');continue}
   const table=add(section,'table','')
   const header=add(table,'tr','')
   for(const key of Object.keys(rows[0]))add(header,'th',key)
   for(const item of rows){
     const tr=add(table,'tr','')
     for(const value of Object.values(item)){
       const td=add(tr,'td','')
       if(value&&typeof value==='object'){
         for(const [k,v] of Object.entries(value))add(td,'div',k+' · '+(v??'—'))
       }else td.textContent=value??'—'
     }
     if(name==='artifacts' && item.id!==data.runtime.active){
       add(add(tr,'td',''),'button','Activate').onclick=async()=>{
        if(!confirm('Switch deployment to '+item.experiment+'?'))return
        const r=await fetch('/api/v1/owner/deploy/'+item.id,{method:'POST',headers:{'X-RoadSense':'1'}})
        if(r.ok)location.reload()
        else root.textContent='Deployment failed. Refresh to check access and artifact availability.'
       }
     }
   }
 }
}
read().catch(()=>root.textContent='Operations unavailable. Check access and refresh.')
