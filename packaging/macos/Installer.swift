import AppKit
for scale in [1,2] {
 let rep = NSBitmapImageRep(bitmapDataPlanes:nil,pixelsWide:680*scale,pixelsHigh:420*scale,bitsPerSample:8,samplesPerPixel:4,hasAlpha:true,isPlanar:false,colorSpaceName:.deviceRGB,bytesPerRow:0,bitsPerPixel:0)!
 NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep:rep)
 let c = NSGraphicsContext.current!.cgContext
 c.scaleBy(x:CGFloat(scale),y:CGFloat(scale))
 func color(_ n:Int)->NSColor {NSColor(srgbRed:CGFloat(n>>16)/255,green:CGFloat(n>>8&255)/255,blue:CGFloat(n&255)/255,alpha:1)}
 NSGradient(starting:color(0xf7faff),ending:color(0xd9f4fa))!.draw(in:NSRect(x:0,y:0,width:680,height:420),angle:-65)
 func title(_ s:String,_ size:CGFloat,_ y:CGFloat,_ weight:NSFont.Weight,_ rgb:Int){
  let a:NSAttributedString = NSAttributedString(string:s,attributes:[.font:NSFont.systemFont(ofSize:size,weight:weight),.foregroundColor:color(rgb)])
  a.draw(at:NSPoint(x:(680-a.size().width)/2,y:420-y-a.size().height/2))
 }
 title("MRI Workbench",32,60,.bold,0x102449)
 title("Kurmak için uygulamayı sağdaki klasöre sürükleyin.",16,99,.regular,0x345370)
 for x in [174,506] {
  let r = NSRect(x:x-75,y:130,width:150,height:150)
  color(0xffffff).withAlphaComponent(0.7).setFill()
  NSBezierPath(roundedRect:r,xRadius:42,yRadius:42).fill()
 }
 let arrow = NSBezierPath()
 arrow.move(to:.init(x:295,y:205))
 arrow.line(to:.init(x:385,y:205))
 arrow.move(to:.init(x:366,y:224))
 arrow.line(to:.init(x:385,y:205))
 arrow.line(to:.init(x:366,y:186))
 arrow.lineWidth=5
 arrow.lineCapStyle = .round
 arrow.lineJoinStyle = .round
 color(0x087f97).setStroke()
 arrow.stroke()
 let edition = CommandLine.arguments.last == "standard" ? "E5 STANDART" : "DENEME SÜRÜMÜ"
 title("\(edition)    /    \(CommandLine.arguments[1])    /    APPLE SILICON",11,381,.semibold,0x426782)
 let name = scale == 1 ? "Install.png" : "Install@2x.png"
 try rep.representation(using:.png,properties:[:])!.write(to:URL(fileURLWithPath:name))
}
