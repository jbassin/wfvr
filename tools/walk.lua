-- Walking costs from Shortest Path Forever's baked navmesh, run outside the game under LuaJIT.
-- Driven by tools/walk.py; not meant to be run by hand.
--
--   luajit tools/walk.lua <addon dir> <continent map id> <from x> <from y> <to x> <to y> [<to x> <to y> ...]
--
-- Coordinates are world yards in UnitPosition's frame (x north, y west), as tools/geo.py's world() returns.
-- Prints one line per target: "<index> <from->target yards|false> <target->from yards|false>", then
-- "points <i> x,y x,y ..." with the walking line to each reachable target (forward direction).
-- Errors go to stderr with a non-zero exit.
local dir, map = arg[1], tonumber(arg[2])
assert(dir and map and #arg >= 6 and #arg % 2 == 0, "usage: walk.lua <addon dir> <map> fx fy tx ty [tx ty ...]")

local ffi = require("ffi")
local bit = require("bit")

-- The client's C_EncodingUtil, which PathGrid.lua uses to unpack the Nav/ grids: base64 then zlib.
ffi.cdef([[
int uncompress(unsigned char *dest, unsigned long *destLen, const unsigned char *source, unsigned long sourceLen);
]])
local okz, zlib = pcall(ffi.load, "z")
if not okz then
	zlib = ffi.load("libz.so.1")
end
local B64 = ffi.new("int16_t[256]")
for i = 0, 255 do
	B64[i] = -1
end
local alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
for i = 1, #alphabet do
	B64[alphabet:byte(i)] = i - 1
end
local band, bor, lshift, rshift = bit.band, bit.bor, bit.lshift, bit.rshift
local function DecodeBase64(s)
	s = s:gsub("=+$", "")
	local n = #s
	if n % 4 == 1 then
		return nil
	end
	local src = ffi.cast("const uint8_t *", s)
	local out = ffi.new("uint8_t[?]", math.floor(n / 4) * 3 + 3)
	local o, i = 0, 0
	while i < n do
		local left = n - i
		local a, b = B64[src[i]], B64[src[i + 1]]
		local c = left > 2 and B64[src[i + 2]] or 0
		local d = left > 3 and B64[src[i + 3]] or 0
		if a < 0 or b < 0 or c < 0 or d < 0 then
			return nil
		end
		local v = bor(lshift(a, 18), lshift(b, 12), lshift(c, 6), d)
		out[o] = rshift(v, 16)
		o = o + 1
		if left > 2 then
			out[o] = band(rshift(v, 8), 255)
			o = o + 1
		end
		if left > 3 then
			out[o] = band(v, 255)
			o = o + 1
		end
		i = i + 4
	end
	return ffi.string(out, o)
end
local OUT = 65536 -- blocks expand to at most 16 KiB; headroom costs nothing
local outbuf, outlen = ffi.new("unsigned char[?]", OUT), ffi.new("unsigned long[1]")
local function DecompressString(s)
	outlen[0] = OUT
	if zlib.uncompress(outbuf, outlen, s, #s) ~= 0 then
		return nil
	end
	return ffi.string(outbuf, tonumber(outlen[0]))
end
C_EncodingUtil = { DecodeBase64 = DecodeBase64, DecompressString = DecompressString }
Enum = { CompressionMethod = { Zlib = 1 } }
C_Timer = { After = function() end }

local ns = {}
local function load(rel)
	local chunk = assert(loadfile(dir .. "/" .. rel))
	chunk("ShortestPathForever", ns)
	if ns.broken then
		error("addon file flagged itself broken: " .. rel)
	end
end
load("Data/RoadCells.lua")
load("Data/RoadEdges.lua")
-- Only this continent's walking map, in Nav.xml's order (the client loads every map; a tool needs one).
local navs = 0
for line in io.lines(dir .. "/Nav/Nav.xml") do
	local file = line:match('file="([^"]+)"')
	if file and file:match("^Nav" .. map .. "[_.]") then
		load("Nav/" .. file)
		navs = navs + 1
	end
end
if navs == 0 then
	io.stderr:write("no walking map for continent " .. map .. "\n")
	os.exit(3)
end
load("Routing/PathCeiling.lua")
load("Routing/PathGrid.lua")
load("Routing/Path.lua")

local Path = ns.Path
-- The in-game ceilings are sized for a few clusters per frame; a one-shot tool can hold a whole continent.
Path.graphKB = 131072
Path.cacheKB = 196608
Path.clusters = 2048
if Path.HasData and not Path.HasData(map) then
	io.stderr:write("walking map for continent " .. map .. " did not load\n")
	os.exit(3)
end

local from = { map = map, x = tonumber(arg[3]), y = tonumber(arg[4]) }
local targets = {}
for i = 5, #arg, 2 do
	targets[#targets + 1] = { map = map, x = tonumber(arg[i]), y = tonumber(arg[i + 1]) }
end
local fwd, why = Path.FindManySync(map, from, targets)
local back, whyBack = Path.FindManySync(map, from, targets, false, true)
if not fwd and not back then
	io.stderr:write("search failed: " .. tostring(why) .. " / " .. tostring(whyBack) .. "\n")
	os.exit(4)
end
local function fmt(c)
	return c and string.format("%.1f", c) or "false"
end
for i = 1, #targets do
	print(i, fmt(fwd and fwd[i]), fmt(back and back[i]))
end
for i, to in ipairs(targets) do
	if fwd and fwd[i] then
		local points = Path.FindSync(map, from, to)
		if points then
			local parts = {}
			for _, p in ipairs(points) do
				parts[#parts + 1] = string.format("%.1f,%.1f", p.x, p.y)
			end
			print("points", i, table.concat(parts, " "))
		end
	end
end
