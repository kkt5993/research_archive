import Foundation
import PDFKit
import Vision
import AppKit
let args = CommandLine.arguments
let url = URL(fileURLWithPath: args[1]); let maxPages = Int(args[2]) ?? 3
guard let doc = PDFDocument(url: url) else { print("ERR open"); exit(1) }
for i in 0..<min(maxPages, doc.pageCount) {
  guard let page = doc.page(at: i) else { continue }
  let r = page.bounds(for: .mediaBox); let s: CGFloat = 2.5
  let w = Int(r.width*s), h = Int(r.height*s)
  let cs = CGColorSpaceCreateDeviceRGB()
  guard let ctx = CGContext(data: nil, width: w, height: h, bitsPerComponent: 8, bytesPerRow: 0, space: cs, bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue) else { continue }
  ctx.setFillColor(CGColor(red:1,green:1,blue:1,alpha:1)); ctx.fill(CGRect(x:0,y:0,width:w,height:h))
  ctx.scaleBy(x: s, y: s); page.draw(with: .mediaBox, to: ctx)
  guard let img = ctx.makeImage() else { continue }
  let req = VNRecognizeTextRequest(); req.recognitionLanguages = ["ko-KR","en-US"]; req.recognitionLevel = .accurate; req.usesLanguageCorrection = true
  try? VNImageRequestHandler(cgImage: img, options: [:]).perform([req])
  print("=== page \(i+1)")
  let obs = (req.results ?? []).sorted { a, b in
    abs(a.boundingBox.minY - b.boundingBox.minY) > 0.008 ? a.boundingBox.minY > b.boundingBox.minY : a.boundingBox.minX < b.boundingBox.minX }
  for o in obs { if let t = o.topCandidates(1).first?.string { print(t) } }
}
