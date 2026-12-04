package unicum
{
   import flash.display.Bitmap;
   import flash.display.BitmapData;
   import flash.display.DisplayObject;
   import flash.display.DisplayObjectContainer;
   import flash.display.Shape;
   import flash.display.Sprite;
   import flash.filters.BlurFilter;
   import flash.geom.ColorTransform;
   import flash.geom.Matrix;
   import flash.geom.Point;
   import flash.geom.Rectangle;
   import net.wg.data.constants.generated.LAYER_NAMES;
   import net.wg.gui.lobby.settings.SettingsWindow;

   // A real backdrop filter behind the settings window: what is behind it,
   // blurred, inside its own frame and nowhere else.
   //
   // The client gives three ways to blur and not one of them does this.
   // GUI.WGUIBackgroundBlur takes a rectangle but draws a pre-blurred copy of
   // the 3D scene as a quad UNDER the whole movie (shaders/custom/
   // ui_background_blur.fx, technique DrawSquare), so it never touches the
   // interface: measured in the client, a rect over the left half of a 2560
   // wide screen dissolved the hangar exactly to x=1280 and left the lobby's
   // own menu text on that half perfectly sharp. A BlurFilter, which is what
   // app.blurBackgroundViews ends up setting (ElementBlurAdapter ->
   // BlurHelper), takes whole display objects and has no notion of a region.
   // And a Gameface view cannot read Scaleform content, because Scaleform is
   // what composites it: ViewWrapper hands it to the screen as a Flash Bitmap
   // whose pixels are baked before the rest of the movie is drawn.
   //
   // So the backdrop is built by hand, and every primitive it needs is one
   // the client already uses in production:
   //
   //   BitmapData.draw of a live subtree    Teaser.drawToBitmap, which
   //                                        snapshots its own glow and text,
   //                                        and ImgDropListDelegate.setProvider
   //   BlurFilter on a display object       BlurHelper.animateBlur
   //   mask                                 24 files, carousels to minimap
   //
   // Four steps. Copy the layers below the window into one bitmap, a little
   // larger than the window on every side. Blur the copy and clip it back to
   // the window. Put it in the window, under the window's own background, so
   // the frame and everything in it draws over the blur. Then mask those same
   // layers OUT of the window's rectangle, which is the step that matters:
   // without it the sharp original stays underneath, and it reads straight
   // through the soft edges of the copy. That is what put the ammunition and
   // the equipment back on screen in every earlier attempt.
   //
   // The garage needs nothing from here. It is behind the whole movie, the
   // engine blurs it in the same rectangle, and it comes through wherever the
   // copy is transparent, which is exactly where the lobby's own Flash was.
   //
   // The copy is a snapshot, which is right for a modal window: nothing in
   // the lobby behind it animates. The one thing that does move, the tank, is
   // the 3D scene, and the engine is blurring that one live.
   public class Backdrop
   {
      // How far past the window's edge the copy reaches, as a multiple of the
      // blur radius. A blur reads the pixels around each one it writes, so a
      // copy cut exactly at the window's edge has nothing to read there and
      // fades out along it.
      private static const MARGIN:Number = 2.0;

      // How far past the screen the four strips of the frame mask reach, so
      // they cover everything the lobby can draw outside the window.
      // Measured off the stage rather than left at some very large number: a
      // mask is a stencil the renderer has to rasterise, and a shape tens of
      // thousands of units across is a bigger thing to ask of it than
      // anything the client masks itself.
      private static const OVERREACH:Number = 2048;

      // Scaleform's own ceiling, and what BlurHelper asks for.
      private static const QUALITY:int = 3;

      private var _clip:Sprite = null;

      private var _pixels:BitmapData = null;

      private var _masked:Array = null;

      private var _frames:Array = null;

      private var _report:String = "idle";

      // Which layer the window was found on, set by findWindow.
      private var _layer:int = -1;

      public function Backdrop()
      {
         super();
      }

      // Build the backdrop. Called once the window's geometry has settled:
      // its first answer is a placeholder and the real box arrives a frame or
      // two later, which Python already waits out.
      // `cut` is the mask step, and it is separate so it can be turned off
      // from Python without a recompile. It is the one step here that
      // reaches into the client's own display list rather than adding to it,
      // and masking a layer container is not something the client does to
      // itself: it masks components. Off, the blur is still there and the
      // sharp original reads faintly through the soft edges of the copy,
      // which is worse but harmless.
      // `gain` and `lift` are the frosting, and they are the difference
      // between a blur and a piece of glass. A blur alone keeps the average
      // brightness of what is behind it and throws away the peaks, so the
      // region reads flatter and duller than it did while measuring exactly
      // as light: on this window, luma 55.3 with the backdrop against 55.4
      // without. What is missing is not light, it is the scattering. Real
      // frosted glass compresses contrast and lifts the blacks, so every
      // bright object behind it becomes part of one wash instead of a
      // recognisable pale blob.
      //
      //     out = in * gain + lift
      //
      // gain 1 and lift 0 leave the copy alone.
      public function raise(radius:int, cut:Boolean = true, gain:Number = 1.0, lift:int = 0) : String
      {
         var bitmap:Bitmap = null;
         var win:DisplayObjectContainer = null;
         var below:Array = null;
         var origin:Point = null;
         var pixels:BitmapData = null;
         var source:DisplayObjectContainer = null;
         var local:Point = null;
         var shift:Matrix = null;
         var soft:Sprite = null;
         var frame:Shape = null;
         var host:DisplayObjectContainer = null;
         var width:int = 0;
         var height:int = 0;
         var margin:int = 0;
         var skipped:int = 0;
         var i:int = 0;
         if(this._clip != null)
         {
            this.drop();
         }
         if(radius < 1)
         {
            this._report = "radius " + radius + " is not a blur";
            return this._report;
         }
         win = this.findWindow();
         if(win == null)
         {
            this._report = "no settings window on screen";
            return this._report;
         }
         width = Math.ceil(win.width);
         height = Math.ceil(win.height);
         if(width < 2 || height < 2)
         {
            this._report = "window measures " + width + "x" + height;
            return this._report;
         }
         below = this.layersBelow();
         if(below.length == 0)
         {
            this._report = "nothing behind the window to copy";
            return this._report;
         }
         margin = Math.ceil(radius * MARGIN);
         origin = win.localToGlobal(new Point(0, 0));
         // One bitmap for all of them: draw composites, so the layers land on
         // top of each other in the order the screen has them.
         pixels = new BitmapData(width + (margin << 1), height + (margin << 1), true, 0);
         for(i = 0; i < below.length; i++)
         {
            source = DisplayObjectContainer(below[i]);
            local = source.globalToLocal(origin);
            shift = new Matrix();
            shift.translate(margin - local.x, margin - local.y);
            // One layer at a time, and one layer that refuses does not cost
            // the others. Some of what the lobby draws is not a Flash shape
            // at all: a modern view arrives as a Bitmap whose pixels come
            // from outside the movie, and a copy of it is not something to
            // count on.
            try
            {
               pixels.draw(source, shift);
            }
            catch(error:Error)
            {
               skipped++;
            }
         }
         this._pixels = pixels;
         // The filter goes on the sprite that holds the bitmap and the clip
         // goes on the one above it. Both on the same object is where Flash
         // starts applying them in an order that is not the one wanted.
         soft = new Sprite();
         bitmap = new Bitmap(pixels);
         if(gain != 1.0 || lift != 0)
         {
            // On the bitmap and not on the sprite that carries the filter,
            // so the frosting happens BEFORE the blur and the blur then
            // works on an image that already has no peaks to smear. On the
            // display object rather than on the BitmapData, because a
            // colour offset written straight into premultiplied pixels
            // tints the transparent ones, and the transparent ones are
            // where the garage has to come through.
            bitmap.transform.colorTransform = new ColorTransform(gain, gain, gain, 1, lift, lift, lift);
         }
         soft.addChild(bitmap);
         soft.filters = [new BlurFilter(radius, radius, QUALITY)];
         this._clip = new Sprite();
         this._clip.mouseEnabled = false;
         this._clip.mouseChildren = false;
         this._clip.addChild(soft);
         this._clip.scrollRect = new Rectangle(margin, margin, width, height);
         // Index 0 of the window itself, so the window's background, its
         // frame, its title bar and all of its content draw over the blur,
         // and so it leaves with the window and needs no cleanup of its own.
         win.addChildAt(this._clip, 0);
         // And now take the sharp original out of the window's rectangle.
         this._masked = [];
         this._frames = [];
         for(i = 0; cut && i < below.length; i++)
         {
            source = DisplayObjectContainer(below[i]);
            host = source.parent;
            if(host == null)
            {
               continue;
            }
            // In the HOST's space, not the container's. A mask is compared
            // against what it masks on the screen, so what decides where it
            // lands is the space of its own parent, and the parent here is
            // the container's. The two coincide while the layer containers
            // sit at the origin unscaled, which they do -- the interface
            // scale is carried by the stage -- so this is the difference
            // between right and right by accident.
            local = host.globalToLocal(origin);
            frame = this.frameAround(local.x, local.y, width, height);
            // A mask has to be on the display list, and in the same space as
            // what it masks: a sibling is both. One per layer, because a
            // single mask object only ever masks the last object it was given
            // to.
            host.addChild(frame);
            source.mask = frame;
            this._masked.push(source);
            this._frames.push(frame);
         }
         this._report = "blur " + radius + " gain " + gain + " lift " + lift + " over " + width + "x" + height + " at " + int(origin.x) + "," + int(origin.y) + ", " + below.length + " layers copied, " + skipped + " refused, " + this._masked.length + " cut";
         return this._report;
      }

      // Put everything back. Safe to call when nothing is up.
      public function drop() : String
      {
         var i:int = 0;
         var frame:Shape = null;
         var cut:int = 0;
         if(this._masked != null)
         {
            cut = this._masked.length;
            for(i = 0; i < cut; i++)
            {
               DisplayObject(this._masked[i]).mask = null;
            }
            this._masked = null;
         }
         if(this._frames != null)
         {
            for(i = 0; i < this._frames.length; i++)
            {
               frame = Shape(this._frames[i]);
               if(frame.parent != null)
               {
                  frame.parent.removeChild(frame);
               }
            }
            this._frames = null;
         }
         if(this._clip != null)
         {
            if(this._clip.parent != null)
            {
               this._clip.parent.removeChild(this._clip);
            }
            this._clip = null;
         }
         if(this._pixels != null)
         {
            this._pixels.dispose();
            this._pixels = null;
         }
         this._report = cut > 0 ? "dropped, " + cut + " layers restored" : "nothing to drop";
         return this._report;
      }

      public function dispose() : void
      {
         this.drop();
      }

      // The window's frame, not the view inside it: AbstractWindowView keeps
      // the IWindow as the display-list PARENT of its content, and it is the
      // frame's box that as_getGeometry answers with.
      //
      // Searched layer by layer off the container manager, and NOT down from
      // App.container, which is not the application's root at all: it reads
      // `instance.toolTipMgr.getContainer()`, a leaf the tooltips live in.
      // A walk from there finds nothing and says so in exactly the same
      // words as a window that is really not open.
      private function findWindow() : DisplayObjectContainer
      {
         var order:Array = LAYER_NAMES.LAYER_ORDER;
         var box:DisplayObjectContainer = null;
         var view:DisplayObject = null;
         var i:int = 0;
         this._layer = -1;
         for(i = 0; i < order.length; i++)
         {
            box = App.containerMgr.getContainer(i) as DisplayObjectContainer;
            if(box == null)
            {
               continue;
            }
            view = this.search(box, 0);
            if(view != null)
            {
               this._layer = i;
               return SettingsWindow(view).window as DisplayObjectContainer;
            }
         }
         return null;
      }

      private function search(node:DisplayObject, depth:int) : DisplayObject
      {
         var box:DisplayObjectContainer = null;
         var hit:DisplayObject = null;
         var i:int = 0;
         var count:int = 0;
         if(node == null)
         {
            return null;
         }
         if(node is SettingsWindow)
         {
            return node;
         }
         // The container, its window, the window's content: three. One spare
         // for a client that wraps it once more, and no walk of the whole
         // lobby.
         if(depth > 4)
         {
            return null;
         }
         box = node as DisplayObjectContainer;
         if(box == null)
         {
            return null;
         }
         count = box.numChildren;
         for(i = 0; i < count; i++)
         {
            hit = this.search(box.getChildAt(i), depth + 1);
            if(hit != null)
            {
               return hit;
            }
         }
         return null;
      }

      // Every layer container that draws under the window, in drawing order.
      // Read off the manager rather than assumed, because which layer a
      // window lands on is the client's business and it has moved before.
      private function layersBelow() : Array
      {
         var below:Array = [];
         var box:DisplayObjectContainer = null;
         var i:int = 0;
         if(this._layer < 0)
         {
            return below;
         }
         for(i = 0; i < this._layer; i++)
         {
            box = App.containerMgr.getContainer(i) as DisplayObjectContainer;
            if(box != null)
            {
               below.push(box);
            }
         }
         return below;
      }

      // Everything except the box, as four strips. Four rectangles and not
      // one rectangle with a hole, because a hole needs a fill winding rule
      // and these need nothing but drawRect.
      private function frameAround(x:Number, y:Number, width:Number, height:Number) : Shape
      {
         var far:Number = Math.max(App.appWidth, App.appHeight) + OVERREACH;
         var frame:Shape = new Shape();
         frame.graphics.beginFill(0, 1);
         frame.graphics.drawRect(-far, -far, far * 2, y + far);
         frame.graphics.drawRect(-far, y + height, far * 2, far - y - height);
         frame.graphics.drawRect(-far, y, x + far, height);
         frame.graphics.drawRect(x + width, y, far - x - width, height);
         frame.graphics.endFill();
         return frame;
      }
   }
}
