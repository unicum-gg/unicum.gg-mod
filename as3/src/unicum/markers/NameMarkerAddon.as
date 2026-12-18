package unicum.markers
{
   import flash.display.DisplayObject;
   import flash.display.Sprite;
   import flash.events.Event;
   import flash.text.TextField;

   // What our marker classes add to the client's vehicle marker: the latest
   // NameMarkerView from unicum.markers.swf, right of the marker's own player
   // name, and every call Python makes for it. The view is rebuilt when that
   // SWF is loaded again (see MarkersBoot.as), and the calls replayed.
   //
   // It reads where the name is drawn from the marker itself, every frame, so
   // it follows whatever the marker shows: ALT, settings, a shortened name.
   public class NameMarkerAddon
   {
      private var _marker:Sprite;

      private var _view:DisplayObject = null;

      private var _calls:Object = {};

      // The view's `layout`, looked up once when the view is built. The view
      // comes from a SWF loaded at run time, so its class is not known here
      // and every call into it has to go through `forward`, which reads the
      // method off the object by name. That is a dictionary lookup and a
      // try/catch per call, and this one call happens every frame for every
      // vehicle on screen, so it is held instead of looked up again. Null
      // when there is no view or it has no such method, which is the same
      // thing `forward` would have found.
      private var _layout:Function = null;

      private var _disposed:Boolean = false;

      public function NameMarkerAddon(marker:Sprite)
      {
         super();
         this._marker = marker;
         MarkersBoot.addons[this] = true;
         MarkersBoot.ensureLoaded();
         this.rebuild();
      }

      public function dispose() : void
      {
         if(this._disposed)
         {
            return;
         }
         this._disposed = true;
         delete MarkersBoot.addons[this];
         this.removeView();
         this._calls = {};
         this._marker = null;
      }

      public function call(name:String, args:Array) : void
      {
         if(this._disposed)
         {
            return;
         }
         this._calls[name] = args;
         this.forward(name, args);
      }

      public function rebuild() : void
      {
         this.removeView();
         if(this._disposed || MarkersBoot.view == null)
         {
            return;
         }
         this._view = new MarkersBoot.view() as DisplayObject;
         if(this._view == null)
         {
            return;
         }
         this._marker.addChild(this._view);
         this._view.addEventListener(Event.ENTER_FRAME, this.onFrame);
         try
         {
            this._layout = Object(this._view)["layout"] as Function;
         }
         catch(e:Error)
         {
            this._layout = null;
         }
         this.forward("setAnchor", [this.nameField()]);
         for(var name:String in this._calls)
         {
            this.forward(name, this._calls[name]);
         }
      }

      private function nameField() : TextField
      {
         try
         {
            return Object(this._marker)["playerNameField"] as TextField;
         }
         catch(e:Error)
         {
         }
         return null;
      }

      private function onFrame(event:Event) : void
      {
         if(this._layout == null)
         {
            return;
         }
         // The try stays: entering one costs nothing in AVM2, it is the
         // lookup by name that did. What is gone is doing that lookup again
         // on every frame of every vehicle. A view that throws is dropped
         // rather than left to throw sixty times a second for the rest of
         // the battle; the badge stops following the name, and the marker
         // itself, which is the client's, is untouched.
         try
         {
            this._layout.call(this._view);
         }
         catch(e:Error)
         {
            this._layout = null;
         }
      }

      private function removeView() : void
      {
         if(this._view != null)
         {
            this._view.removeEventListener(Event.ENTER_FRAME, this.onFrame);
            if(this._view.parent != null)
            {
               this._view.parent.removeChild(this._view);
            }
            this._view = null;
         }
         this._layout = null;
      }

      private function forward(name:String, args:Array) : void
      {
         if(this._view == null)
         {
            return;
         }
         try
         {
            var method:Function = Object(this._view)[name] as Function;
            if(method != null)
            {
               method.apply(this._view, args);
            }
         }
         catch(e:Error)
         {
         }
      }
   }
}
