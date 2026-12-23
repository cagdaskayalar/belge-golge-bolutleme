function Str(el)
  if FORMAT ~= "typst" or not el.text:find("’", 1, true) then
    return nil
  end

  local output = {}
  local start = 1
  while true do
    local first, last = el.text:find("’", start, true)
    if not first then
      break
    end
    if first > start then
      table.insert(output, pandoc.Str(el.text:sub(start, first - 1)))
    end
    table.insert(output, pandoc.RawInline("typst", '#text("\\u{2019}")'))
    start = last + 1
  end
  if start <= #el.text then
    table.insert(output, pandoc.Str(el.text:sub(start)))
  end
  return output
end
