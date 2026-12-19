// Draws the recipe key images (144x144 PNG): app icons above the recipe name, or a dim "+" for an empty slot.
// Usage: swift worksp_recipe_icons.swift <spec.json>   spec = [{"path":..,"slot":n,"name":..|"","apps":[bundle ids]}]
import AppKit

let spec = try! JSONSerialization.jsonObject(with: Data(contentsOf: URL(fileURLWithPath: CommandLine.arguments[1]))) as! [[String: Any]]
for key in spec {
  let name = key["name"] as! String, apps = key["apps"] as! [String], slot = key["slot"] as! Int
  let rep = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: 144, pixelsHigh: 144, bitsPerSample: 8, samplesPerPixel: 4,
                             hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
  NSGraphicsContext.saveGraphicsState()
  NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: rep)
  let empty = apps.isEmpty
  let top = empty ? NSColor(white: 0.20, alpha: 1) : NSColor(srgbRed: 0.72, green: 0.45, blue: 0.05, alpha: 1)
  let bottom = empty ? NSColor(white: 0.11, alpha: 1) : NSColor(srgbRed: 0.36, green: 0.20, blue: 0.02, alpha: 1)
  NSGradient(starting: top, ending: bottom)!.draw(in: NSRect(x: 0, y: 0, width: 144, height: 144), angle: -60)
  let p = NSMutableParagraphStyle(); p.alignment = .center; p.lineBreakMode = .byWordWrapping
  func text(_ s: String, _ size: CGFloat, _ r: NSRect, _ c: NSColor) {
    (s as NSString).draw(with: r, options: [.usesLineFragmentOrigin, .truncatesLastVisibleLine],
                         attributes: [.font: NSFont.systemFont(ofSize: size, weight: .bold), .foregroundColor: c, .paragraphStyle: p])
  }
  if empty {
    text("+", 62, NSRect(x: 0, y: 46, width: 144, height: 76), NSColor(white: 0.55, alpha: 1))
    text("Recipe \(slot)", 19, NSRect(x: 2, y: 10, width: 140, height: 26), NSColor(white: 0.55, alpha: 1))
  } else {
    let shown = Array(apps.prefix(4))
    let size: CGFloat = shown.count > 2 ? (shown.count > 3 ? 33 : 44) : 60
    var x = (144 - size * CGFloat(shown.count)) / 2
    for id in shown {
      if let url = NSWorkspace.shared.urlForApplication(withBundleIdentifier: id) {
        NSWorkspace.shared.icon(forFile: url.path).draw(in: NSRect(x: x, y: 66 + (66 - size) / 2, width: size, height: size))
      }
      x += size
    }
    text(name, 20, NSRect(x: 4, y: 8, width: 136, height: 50), .white)
  }
  NSGraphicsContext.restoreGraphicsState()
  let url = URL(fileURLWithPath: key["path"] as! String)
  try! FileManager.default.createDirectory(at: url.deletingLastPathComponent(), withIntermediateDirectories: true)
  try! rep.representation(using: .png, properties: [:])!.write(to: url)
}
print(spec.count, "recipe icons drawn")
