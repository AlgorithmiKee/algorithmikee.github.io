-- Only notes selected in publish.toml are staged under posts/. Resolve ".."
-- within that tree so a link can't match the homepage or an unrelated file.
local function published(file)
  local posts = pandoc.path.join{quarto.project.directory, "posts"}
  local source = pandoc.path.make_relative(quarto.doc.input_file, posts)
  if pandoc.path.is_absolute(source) or pandoc.path.is_absolute(file) then return false end

  local parts = {posts}
  local relative = pandoc.path.join{pandoc.path.directory(source), file}
  for _, part in ipairs(pandoc.path.split(relative)) do
    if part == ".." then
      if #parts == 1 then return false end
      table.remove(parts)
    elseif part ~= "." then
      table.insert(parts, part)
    end
  end
  return pandoc.path.exists(pandoc.path.join(parts))
end

function Link(link)
  local path, suffix = link.target:match("^([^?#]+)(.*)$")
  if not path or path:match("^/") or path:match("^%a[%w+.-]*:") then return end

  local stem = path:match("^(.*)%.[mM][dD]$")
  if not stem then return end

  -- Decode URL escapes only for the filesystem lookup.
  local file = stem:gsub("%%(%x%x)", function(hex)
    return string.char(tonumber(hex, 16))
  end)
  if published(file .. ".qmd") then
    link.target = stem .. ".html" .. suffix
    return link
  end
end
