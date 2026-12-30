-- 문단 머리기호(가. / 1) / 가) / (1) / ❍ / - / ※ / *)를 보고 들여쓰기 단계를 붙인다.
local rules = {
  {"^%d+%)%s", 1}, {"^%(%d+%)%s", 3},
}
local ga = {["가"]=1,["나"]=1,["다"]=1,["라"]=1,["마"]=1,["바"]=1,["사"]=1,["아"]=1,["자"]=1,["차"]=1,["카"]=1,["타"]=1,["파"]=1,["하"]=1}
local function level(s, prev)
  for _, r in ipairs(rules) do if s:match(r[1]) then return r[2], r[2] end end
  local first = s:sub(1, 3)
  if ga[first] then
    if s:sub(4, 5) == ". " then return 0, 0 end
    if s:sub(4, 5) == ") " then return 2, 2 end
  end
  if s:match("^❍") or s:match("^◦") then return 2, 2 end
  if s:match("^%- ") or s:match("^•") then return math.min(prev + 1, 4), prev end
  if s:match("^※") or s:match("^%*") then return math.min(prev + 1, 4), prev, true end
  return prev > 0 and prev or 0, prev
end
local function walk(blocks, prev)
  local out = pandoc.List()
  for _, b in ipairs(blocks) do
    if b.t == "Header" then prev = 0; out:insert(b)
    elseif b.t == "Para" and not (#b.content == 1 and b.content[1].t == "Math") then
      local lv, nxt, note = level(pandoc.utils.stringify(b), prev)
      prev = nxt
      local s = pandoc.utils.stringify(b)
      local cls = {"lv" .. lv, note and "note" or "txt"}
      if ga[s:sub(1, 3)] and s:sub(4, 5):match("^[.)] $") or s:match("^%(?%d+%)%s") or s:match("^[-*]+ ") or (s:match("^❍") or s:match("^※") or s:match("^•") or s:match("^◦") or s:match("^￭") or s:match("^▸")) then cls[#cls + 1] = "hang" end
      out:insert(pandoc.Div({b}, pandoc.Attr("", cls)))
    elseif b.t == "Div" and (b.classes:includes("box") or b.classes:includes("form")) then
      b.content = walk(b.content, 0); out:insert(b)
    else out:insert(b) end
  end
  return out
end
function Pandoc(d) d.blocks = walk(d.blocks, 0); return d end
