import {createContext,useContext,useState,useRef,useEffect,useCallback,useMemo,type ReactNode} from 'react';
import {useFloating,offset,flip,shift,size,autoUpdate,useHover,useFocus,useClick,useDismiss,useInteractions,safePolygon,FloatingPortal} from '@floating-ui/react';
import {Pin,X,ExternalLink} from 'lucide-react';
import type {TooltipEntry,Keyword} from './types';
export const assetUrl=(path:string)=>/^(?:https?:)?\/\//i.test(path)?path:import.meta.env.BASE_URL+path.replace(/^\/+/, '');
export const WholeWordContext=createContext(false);
export function searchMatches(text:string|undefined,query:string,whole=false){return !!text&&(whole?` ${text} `.includes(` ${query} `):text.includes(query))}
export const EntityContext=createContext<{tooltips:Record<string,TooltipEntry>;keywords:Record<string,Keyword>;names:boolean}>({tooltips:{},keywords:{},names:false});
export function rarityColor(t:TooltipEntry){return t.category==='unique'?'#af6025':['skill','support'].includes(t.category)?'#1ba29b':['ascendancy','passive'].includes(t.category)?'#d4af6a':['currency','base'].includes(t.category)?'#aa9e82':'#e5d3b3'}
function KeywordLink({id,children,enabled}:{id:string;children:ReactNode;enabled:boolean}){
 const {keywords}=useContext(EntityContext);const entry=keywords[id];const [open,setOpen]=useState(false);
 const {refs,floatingStyles,context}=useFloating({open,onOpenChange:setOpen,placement:'bottom',strategy:'fixed',middleware:[offset(8),flip(),shift({padding:12})],whileElementsMounted:autoUpdate});
 const {getReferenceProps,getFloatingProps}=useInteractions([useHover(context,{enabled:enabled&&!!entry,handleClose:safePolygon()}),useFocus(context,{enabled:enabled&&!!entry}),useClick(context,{enabled:enabled&&!!entry}),useDismiss(context)]);
 return <><button type="button" className="keyword underline decoration-dotted underline-offset-4" ref={refs.setReference} {...getReferenceProps()} aria-label={enabled?undefined:'Fija el tooltip para explorar esta palabra clave'}>{children}</button>{open&&entry&&<FloatingPortal><div ref={refs.setFloating} style={floatingStyles} {...getFloatingProps()} className="keyword-popover" role="dialog" aria-label={entry.nameEs}><strong>{entry.nameEs}</strong><button className="close-mini" onClick={()=>setOpen(false)} aria-label="Cerrar palabra clave"><X size={14}/></button><p><StatText text={entry.bodyEs} pinned={false}/></p><a href={entry.poe2dbUrl} target="_blank" rel="noreferrer">PoE2DB ↗</a></div></FloatingPortal>}</>
}
function StatText({text,pinned}:{text:string;pinned:boolean}){return <>{text.split(/(\{\{(?:v|kw:[^|}]+)\|[^}]*\}\})/g).map((part,i)=>{const m=part.match(/^\{\{([^|]+)\|([^}]*)\}\}$/);return !m?part:m[1]==='v'?<span className="stat-value" key={i}>{m[2]}</span>:<KeywordLink key={i} id={m[1].slice(3)} enabled={pinned}>{m[2]}</KeywordLink>})}</>}
export function PoE2Tooltip({entry,pinned,onNavigate}:{entry:TooltipEntry;pinned:boolean;onNavigate:(slug:string)=>void}){
 const {tooltips}=useContext(EntityContext);const [artError,setArtError]=useState(false);
 const group=(lines:string[],cls='')=>lines.length>0&&<div className={`stat-group ${cls}`}>{lines.map((s,i)=><div key={i}><StatText text={s} pinned={pinned}/></div>)}</div>;
 return <div className={`poe-tooltip ${entry.iconUrl&&!artError?'with-art':''}`} style={{'--rarity':rarityColor(entry)} as React.CSSProperties}>
 {entry.bgUrl&&<img className="tooltip-bg" src={assetUrl(entry.bgUrl)} alt=""/>}{entry.iconUrl&&!artError&&<div className="item-art"><img src={assetUrl(entry.iconUrl)} alt="" onError={()=>setArtError(true)}/></div>}
 <div className="tooltip-content"><header><h3>{entry.nameEs}</h3>{entry.typeLineEs&&<div>{entry.typeLineEs}</div>}<small>{entry.nameEn} · {entry.categoryLabelEs}</small></header>
 {group(entry.properties,'properties')}{group(entry.requirements,'requirements')}
 {entry.grantsSkill&&<div className="grants">{entry.grantsSkill.iconUrl&&<img src={assetUrl(entry.grantsSkill.iconUrl)} alt=""/>}<span>{entry.grantsSkill.rawText?<StatText text={entry.grantsSkill.rawText} pinned={pinned}/>:`Otorga la habilidad: ${entry.grantsSkill.nameEs}`}</span>{entry.grantsSkill.slug&&tooltips[entry.grantsSkill.slug]&&<button className="granted-skill" onClick={()=>onNavigate(entry.grantsSkill!.slug!)}>Ver {entry.grantsSkill.nameEs} →</button>}</div>}
 {group(entry.implicits)}{group(entry.explicits)}{entry.description&&group([entry.description],'tooltip-description')}{entry.flavourEs&&<p className="flavour">{entry.flavourEs}</p>}
 <footer><span>{entry.isPreview10?'Vista previa 1.0 (ES)':entry.isEnglishOnly?'PoE2DB (EN ? pre-1.0)':'PoE2DB (ES ? pre-1.0)'}</span><a href={entry.poe2dbUrl} target="_blank" rel="noreferrer">Ver en PoE2DB <ExternalLink size={11}/></a></footer><div className="pin-hint"><Pin size={11}/>{pinned?'Fijado · explora las palabras subrayadas':'Haz clic en el término para fijar'}</div></div></div>
}

type Active={referenceEl:HTMLElement;slug:string;pinned:boolean;parents:string[]};
type Controller={referenceEl:HTMLElement|null;show:(el:HTMLElement,slug:string,pin?:boolean)=>void;leave:()=>void};
const TooltipController=createContext<Controller>({referenceEl:null,show:()=>{},leave:()=>{}});
export function TooltipProvider({children}:{children:ReactNode}){
 const {tooltips}=useContext(EntityContext);const [active,setActive]=useState<Active|null>(null);const activeRef=useRef(active);activeRef.current=active;
 const timer=useRef<ReturnType<typeof setTimeout>|null>(null);
 const cancel=useCallback(()=>{if(timer.current)clearTimeout(timer.current)},[]);
 const close=useCallback(()=>{cancel();setActive(null)},[cancel]);
 const show=useCallback((referenceEl:HTMLElement,slug:string,pin=false)=>{cancel();setActive(old=>old?.pinned&&!pin?old:{referenceEl,slug,pinned:pin,parents:[]})},[cancel]);
 const leave=useCallback(()=>{cancel();timer.current=setTimeout(()=>setActive(old=>old?.pinned?old:null),180)},[cancel]);
 const controller=useMemo(()=>({show,leave,referenceEl:active?.referenceEl||null}),[show,leave,active?.referenceEl]);
 const {refs,floatingStyles}=useFloating({open:!!active,elements:{reference:active?.referenceEl||null},placement:'top-start',strategy:'fixed',middleware:[offset(10),flip(),shift({padding:14,crossAxis:true}),size({padding:14,apply({availableHeight,elements}){elements.floating.style.maxHeight=`${Math.max(0,availableHeight)}px`}})],whileElementsMounted:autoUpdate});
 useEffect(()=>{const key=(e:KeyboardEvent)=>{if(e.key==='Escape'&&!document.querySelector('.keyword-popover'))close()};const outside=(e:PointerEvent)=>{const target=e.target;if(target instanceof Element&&(target.closest('.tooltip-floating,.keyword-popover')||activeRef.current?.referenceEl.contains(target)))return;close()};document.addEventListener('keydown',key);document.addEventListener('pointerdown',outside);return ()=>{cancel();document.removeEventListener('keydown',key);document.removeEventListener('pointerdown',outside)}},[close,cancel]);
 const entry=active&&tooltips[active.slug];
 return <TooltipController.Provider value={controller}>{children}{active&&entry&&<FloatingPortal><div ref={refs.setFloating} style={floatingStyles} className="tooltip-floating" role="dialog" aria-label={entry.nameEs} onMouseEnter={cancel} onMouseLeave={leave} onFocus={()=>setActive(a=>a?{...a,pinned:true}:a)}>
 <div className="tooltip-controls"><button className="tooltip-close" onClick={close} aria-label="Cerrar tooltip"><X size={16}/></button>{active.parents.length>0&&<button className="tooltip-back" onClick={()=>setActive(a=>a?{...a,slug:a.parents[a.parents.length-1],parents:a.parents.slice(0,-1),pinned:true}:a)}>← Volver a {tooltips[active.parents[active.parents.length-1]]?.nameEs}</button>}</div>
 <PoE2Tooltip key={entry.slug} entry={entry} pinned={active.pinned} onNavigate={slug=>setActive(a=>a?{...a,slug,pinned:true,parents:[...a.parents,a.slug]}:a)}/></div></FloatingPortal>}</TooltipController.Provider>
}
export function normalizeSearch(text:string){return text.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().replace(/[\u2019\u2018'`]/g,'').replace(/[^\p{L}\p{N}]+/gu,' ').trim()}
function Highlight({text,query}:{text:string;query:string}){
 const whole=useContext(WholeWordContext);const q=normalizeSearch(query);if(!q)return <>{text}</>;
 // Keep offsets into the original string while normalizing accents and punctuation.
 let normalized='';const starts:number[]=[];const ends:number[]=[];
 for(let i=0;i<text.length;){const char=String.fromCodePoint(text.codePointAt(i)!);const end=i+char.length;let n=char.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().replace(/[\u2019\u2018'`]/g,'').replace(/[^\p{L}\p{N}]+/gu,' ');if(n===' '&&normalized.endsWith(' ')){ends[ends.length-1]=end;n=''}for(const c of n){normalized+=c;starts.push(i);ends.push(end)}i=end}
 const result:ReactNode[]=[];let cursor=0;let at=normalized.indexOf(q);while(at!==-1){if(whole&&((at>0&&normalized[at-1]!==' ')||(at+q.length<normalized.length&&normalized[at+q.length]!==' '))){at=normalized.indexOf(q,at+1);continue}const start=starts[at],end=ends[at+q.length-1];result.push(text.slice(cursor,start),<mark className="search-hit" key={start}>{text.slice(start,end)}</mark>);cursor=end;at=normalized.indexOf(q,at+q.length)}result.push(text.slice(cursor));return <>{result}</>
}
function Entity({slug,label,highlight}:{slug:string;label:string;highlight:string}){
 const {tooltips,names}=useContext(EntityContext);const whole=useContext(WholeWordContext);const {show,leave,referenceEl}=useContext(TooltipController);const button=useRef<HTMLButtonElement>(null);const entry=tooltips[slug];
 if(!entry)return <Highlight text={label} query={highlight}/>;
 return <><button type="button" className="entity" ref={button} aria-expanded={referenceEl!==null&&referenceEl===button.current} style={{'--entity':rarityColor(entry)} as React.CSSProperties} onMouseEnter={e=>show(e.currentTarget,slug)} onMouseLeave={leave} onFocus={e=>show(e.currentTarget,slug)} onBlur={leave} onClick={e=>show(e.currentTarget,slug,true)} aria-haspopup="dialog"><Highlight text={label} query={highlight}/></button>{(names||!!normalizeSearch(highlight)&&!searchMatches(normalizeSearch(label),normalizeSearch(highlight),whole)&&searchMatches(normalizeSearch(entry.nameEn),normalizeSearch(highlight),whole))&&normalizeSearch(entry.nameEn)!==normalizeSearch(label)&&<small className="english-name"> (<Highlight text={entry.nameEn} query={highlight}/>)</small>}</>
}
export function RichPatchText({text,highlight=''}:{text:string;highlight?:string}){return <>{text.split(/(\{\{[^|}]+\|[^}]*\}\})/g).map((part,i)=>{const m=part.match(/^\{\{([^|]+)\|([^}]*)\}\}$/);return m?<Entity key={i} slug={m[1]} label={m[2]} highlight={highlight}/>:<Highlight key={i} text={part} query={highlight}/>})}</>}
