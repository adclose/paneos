# SPDX-License-Identifier: GPL-3.0-or-later
import cairocffi as c, math, sys
W,H=2560,1440
s=c.ImageSurface(c.FORMAT_RGB24,W,H);x=c.Context(s)
g=c.LinearGradient(0,0,W,H)
for o,r in((0,(.80,.89,.97)),(.5,(.62,.79,.95)),(1,(.36,.60,.90))):g.add_color_stop_rgb(o,*r)
x.set_source(g);x.paint()
g=c.RadialGradient(W*.72,H*.22,0,W*.72,H*.22,W*.45);g.add_color_stop_rgba(0,1,1,1,.75);g.add_color_stop_rgba(1,1,1,1,0);x.set_source(g);x.paint()
# layered translucent ribbons
for i in range(9):
    t=i/8; b=H*(.40+.075*i); a=150-9*i; ph=.9+i*.42
    f=lambda u:b+a*math.sin(u*2.4*math.pi*.8+ph)+70*math.sin(u*math.pi*3.1+ph*1.7)*(1-t*.5)
    x.move_to(0,H)
    for k in range(0,W+9,8):x.line_to(k,f(k/W))
    x.line_to(W,H);x.close_path()
    g=c.LinearGradient(0,b-a,W*.35,b+a+420)
    g.add_color_stop_rgba(0,.42-.36*t,.72-.40*t,1-.12*t,.50);g.add_color_stop_rgba(1,.10-.08*t,.42-.26*t,.88-.28*t,.62)
    x.set_source(g);x.fill()
    x.move_to(0,f(0))
    for k in range(8,W+9,8):x.line_to(k,f(k/W))
    x.set_source_rgba(1,1,1,.34-.03*i);x.set_line_width(2.2);x.stroke()
s.write_to_png(sys.argv[1])
