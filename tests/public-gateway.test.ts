import assert from 'node:assert/strict'
import http from 'node:http'
import test, { type TestContext } from 'node:test'
import { once } from 'node:events'
import { setTimeout as delay } from 'node:timers/promises'
import { canCacheRequest, createPublicGateway } from '../scripts/public-gateway.mjs'

async function listen(server: http.Server) {
 server.listen(0,'127.0.0.1'); await once(server,'listening')
 return `http://127.0.0.1:${(server.address() as {port:number}).port}`
}
async function fixture(t: TestContext, handler: http.RequestListener, options = {}) {
 const backend = http.createServer(handler), upstream = await listen(backend)
 const gateway = createPublicGateway({upstream,...options}), origin = await listen(gateway)
 t.after(async()=>{
  gateway.closeAllConnections(); backend.closeAllConnections()
  await Promise.all([new Promise<void>(resolve=>gateway.close(()=>resolve())),new Promise<void>(resolve=>backend.close(()=>resolve()))])
 })
 return origin
}
function html(response:http.ServerResponse, body='public') {
 response.writeHead(200,{'content-type':'text/html','cache-control':'s-maxage=3600','vary':'RSC, Next-Router-State-Tree'})
 response.end(body)
}

test('only canonical anonymous document requests are eligible for caching',()=>{
 const request={method:'GET',url:'/',headers:{}}
 assert.equal(canCacheRequest(request),true)
 for (const headers of [{cookie:'session=abc'},{authorization:'Bearer abc'},{rsc:'1'},{'next-router-state-tree':'x'},{'next-router-prefetch':'1'},{'next-url':'/about'},{range:'bytes=0-3'},{'cache-control':'no-cache'},{'if-none-match':'tag'}]) assert.equal(canCacheRequest({...request,headers}),false)
 for (const url of ['/admin','/api/media/file/photo.jpg','/?_rsc=x','/projects/detail','//example.com','/\\example.com','http://example.com']) assert.equal(canCacheRequest({...request,url}),false)
 assert.equal(canCacheRequest({...request,method:'POST'}),false)
 assert.throws(()=>createPublicGateway({upstream:'http://example.com'}),/loopback/)
})

test('a cold burst is coalesced, then HTML and gzip buffers are reused',async t=>{
 let calls=0
 const origin=await fixture(t,async(_req,res)=>{calls++;await delay(25);html(res,'same public page')})
 const results=await Promise.all(Array.from({length:20},()=>fetch(origin)))
 assert.ok((await Promise.all(results.map(result=>result.text()))).every(body=>body==='same public page'))
 assert.equal(calls,1)
 const hit=await fetch(origin,{headers:{'Accept-Encoding':'gzip'}})
 assert.equal(hit.headers.get('x-portfolio-cache'),'HIT')
 assert.equal(hit.headers.get('content-encoding'),'gzip')
 assert.equal(await hit.text(),'same public page')
 const plain=await fetch(origin,{headers:{'Accept-Encoding':'gzip;q=0, identity'}})
 assert.equal(plain.headers.get('content-encoding'),null)
 assert.equal(await plain.text(),'same public page')
 assert.equal(calls,1)
})

test('cookies, API calls, RSC and query variants bypass the document cache',async t=>{
 let calls=0
 const origin=await fixture(t,(req,res)=>{calls++;html(res,req.headers.cookie?'private':'public')})
 await (await fetch(origin)).text()
 for (const headers of ([{cookie:'session=abc'},{authorization:'Bearer abc'},{rsc:'1'},{'next-router-prefetch':'1'}] as Record<string,string>[])) {
  const result=await fetch(origin,{headers});assert.equal(result.headers.get('x-portfolio-cache'),'BYPASS');await result.text()
 }
 for (const path of ['/api/users/me','/admin','/?_rsc=value']) {
  const result=await fetch(origin+path);assert.equal(result.headers.get('x-portfolio-cache'),'BYPASS');await result.text()
 }
 assert.equal(calls,8)
 const publicResult=await fetch(origin);assert.equal(await publicResult.text(),'public');assert.equal(calls,8)
})

test('upstream private responses and Set-Cookie are never stored or shared',async t=>{
 let calls=0
 const origin=await fixture(t,(_req,res)=>{
  calls++;res.writeHead(200,{'content-type':'text/html','cache-control':'private, no-store','set-cookie':`session=${calls}; HttpOnly`});res.end(String(calls))
 })
 const one=await fetch(origin);const first=await one.text()
 const two=await fetch(origin);const second=await two.text()
 assert.notEqual(first,second)
 assert.equal(one.headers.get('x-portfolio-cache'),'BYPASS')
 assert.ok(two.headers.get('set-cookie')?.includes('HttpOnly'))
})

test('successful CMS writes immediately clear cached public documents',async t=>{
 let version=1
 const origin=await fixture(t,(req,res)=>{if(req.method==='POST'){version++;res.end('saved')}else html(res,`version ${version}`)})
 assert.equal(await(await fetch(origin)).text(),'version 1')
 await(await fetch(origin+'/api/projects/1',{method:'POST',body:'{}'})).text()
 assert.equal(await(await fetch(origin)).text(),'version 2')
})

test('a read started before a CMS write cannot refill the cache with old content',async t=>{
 let release!:()=>void, started!:()=>void, version=1
 const waiting=new Promise<void>(resolve=>{started=resolve})
 const gate=new Promise<void>(resolve=>{release=resolve})
 let first=true
 const origin=await fixture(t,async(req,res)=>{
  if(req.method==='POST'){version=2;res.end('saved');return}
  const value=version
  if(first){first=false;started();await gate}
  html(res,`version ${value}`)
 })
 const reading=fetch(origin)
 await waiting
 await(await fetch(origin+'/admin/globals/site-settings',{method:'POST'})).text()
 release()
 assert.equal(await(await reading).text(),'version 2')
 assert.equal(await(await fetch(origin)).text(),'version 2')
})

test('TTL expiry and entry limits bound the page cache',async t=>{
 let calls=0
 const origin=await fixture(t,(_req,res)=>{calls++;html(res)}, {ttlMs:30,maxEntries:1})
 await(await fetch(origin)).text();await(await fetch(origin)).text();assert.equal(calls,1)
 await delay(40);await(await fetch(origin)).text();assert.equal(calls,2)
 await(await fetch(origin+'/about')).text();await(await fetch(origin)).text();assert.equal(calls,4)
})


test('origin no-store, zero shared TTL and unsupported Vary policies remain authoritative',async t=>{
 const origin=await fixture(t,(req,res)=>{
  const policy=req.url==='/about'?'public, max-age=3600, s-maxage=0':'s-maxage=3600'
  res.writeHead(200,{'content-type':'text/html','cache-control':policy,...(req.url==='/'?{vary:'Accept-Language'}:{})});res.end('policy')
 })
 for(const path of ['/','/about']) {
  const result=await fetch(origin+path);await result.text()
  assert.equal(result.headers.get('x-portfolio-cache'),'BYPASS')
 }
})

test('proxy preserves authorization, multipart bytes and Set-Cookie headers',async t=>{
 const original='--boundary\r\nContent-Disposition: form-data; name="file"\r\n\r\nprivate bytes\r\n--boundary--'
 let payload='',authorization='',contentType=''
 const origin=await fixture(t,(req,res)=>{
  authorization=String(req.headers.authorization);contentType=String(req.headers['content-type'])
  req.setEncoding('utf8');req.on('data',chunk=>{payload+=chunk});req.on('end',()=>{
   res.writeHead(200,{'set-cookie':['one=1; HttpOnly','two=2; Secure'],'cache-control':'no-store'});res.end('uploaded')
  })
 })
 const result=await fetch(origin+'/api/media',{method:'POST',headers:{Authorization:'JWT test-token','Content-Type':'multipart/form-data; boundary=boundary'},body:original})
 assert.equal(await result.text(),'uploaded');assert.equal(payload,original)
 assert.equal(authorization,'JWT test-token');assert.equal(contentType,'multipart/form-data; boundary=boundary')
 assert.equal(result.headers.getSetCookie().length,2)
 assert.equal(result.headers.get('x-portfolio-cache'),'BYPASS')
})
