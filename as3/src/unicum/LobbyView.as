package unicum
{
   import net.wg.infrastructure.base.AbstractView;

   // The mod's one view in the lobby, loaded by src/unicum/views.py.
   //
   // One view, not one per feature: the lobby's service layer is a
   // single-view container, and loading a second view there destroys the
   // first. The features live in their own classes:
   //
   //   TitleHtml   profile window titles that render HTML
   //   RoomTools   the skirmish room's members sort and average
   //   ContactColumns  the contacts list's flags and rating, right of each row
   //   SettingsTabs    the unicum.gg tab of the game's settings window
   //   Backdrop        the blur behind the settings window
   //   LoginAccounts   the account selector under the login screen's server
   //                   dropdown. In this view because the login screen is
   //                   this app: the client has only `scaleform/lobby` and
   //                   `scaleform/battle`, and the form is a view of the
   //                   first, so this one is already loaded when it appears.
   //   LoginGameCenter the "Open Game Center" button on the login screen's
   //                   Game Center card.
   //   LoginGcReturn   the "use the Game Center account" button on the login
   //                   screen's e-mail form, the way back to the card.
   //
   // Python reads and writes RoomTools' state through the GFx proxy, which
   // sees this view's public properties, so they are forwarded here.
   public class LobbyView extends AbstractView
   {
      private var _titles:TitleHtml;

      private var _room:RoomTools;

      private var _contacts:ContactColumns;

      private var _settingsTabs:SettingsTabs;

      private var _backdrop:Backdrop;

      private var _accounts:LoginAccounts;

      private var _gameCenter:LoginGameCenter;

      private var _gcReturn:LoginGcReturn;

      public function LobbyView()
      {
         super();
      }

      // Whether this view can blur what is behind the settings window.
      // Asked rather than assumed, for the same reason as takesFlags: Python
      // reloads when a file is saved and the view only at the next client
      // start, so Python must not make the window translucent while the
      // running view is too old to put anything behind it. A view that cannot
      // answer raises, and raising means no.
      public function takesBackdrop() : Boolean
      {
         return true;
      }

      // Copy what is behind the settings window, blur the copy and put it in
      // the window. Returns what it did, for Python to log.
      public function raiseBackdrop(radius:int, cut:Boolean = true, gain:Number = 1.0, lift:int = 0) : String
      {
         return this._backdrop != null ? this._backdrop.raise(radius, cut, gain, lift) : "no backdrop";
      }

      public function dropBackdrop() : String
      {
         return this._backdrop != null ? this._backdrop.drop() : "no backdrop";
      }

      public function get sortMode() : String
      {
         return this._room != null ? this._room.sortMode : "";
      }

      public function set sortMode(value:String) : void
      {
         if(this._room != null)
         {
            this._room.sortMode = value;
         }
      }

      // The order in force, for Python to notice the player changing it. A
      // call, not the property above: a property is read once by the proxy
      // Python holds this view by and answered from that copy ever after.
      public function takeSortMode() : String
      {
         return this._room != null ? this._room.sortMode : "";
      }

      // What the room's lists actually found, for Python to log. A call for
      // the same reason as takeSortMode: a property is read once by the
      // proxy and answered from that copy ever after.
      public function takeRoomReport() : String
      {
         return this._room != null ? this._room.report() : "no room tools";
      }

      // Whether this view draws the detachment's flags itself.
      //
      // Asked rather than assumed, because the two halves of this mod do
      // not arrive together: Python reloads the moment a file is saved and
      // the view only at the next client start. Python taking the flags off
      // the names while the running view cannot draw them yet is a list
      // with no flags at all, for as long as the session lasts. A view too
      // old to answer this raises, and raising means no.
      public function takesFlags() : Boolean
      {
         return true;
      }

      public function get sortLabels() : String
      {
         return this._room != null ? this._room.sortLabels : "";
      }

      public function set sortLabels(value:String) : void
      {
         if(this._room != null)
         {
            this._room.sortLabels = value;
         }
      }

      public function get ratingByPlayer() : String
      {
         return this._room != null ? this._room.ratingByPlayer : "";
      }

      public function set ratingByPlayer(value:String) : void
      {
         if(this._room != null)
         {
            this._room.ratingByPlayer = value;
         }
      }

      public function get averageHtml() : String
      {
         return this._room != null ? this._room.averageHtml : "";
      }

      public function set averageHtml(value:String) : void
      {
         if(this._room != null)
         {
            this._room.averageHtml = value;
         }
      }

      public function get ratingHtmlByPlayer() : String
      {
         return this._room != null ? this._room.ratingHtmlByPlayer : "";
      }

      public function set ratingHtmlByPlayer(value:String) : void
      {
         if(this._room != null)
         {
            this._room.ratingHtmlByPlayer = value;
         }
      }

      // The flags column travels the same way as the badges one, and needs
      // the same relay. Without it the write lands on this class, which is
      // sealed, so Flash raises #1056 and the flags never reach RoomTools:
      // 742 of them in one room on 2026-12-05, and a column that drew
      // nothing while the log said the rows had been sent.
      public function get flagsHtmlByPlayer() : String
      {
         return this._room != null ? this._room.flagsHtmlByPlayer : "";
      }

      public function set flagsHtmlByPlayer(value:String) : void
      {
         if(this._room != null)
         {
            this._room.flagsHtmlByPlayer = value;
         }
      }

      public function get ratingHeader() : String
      {
         return this._room != null ? this._room.ratingHeader : "";
      }

      public function set ratingHeader(value:String) : void
      {
         if(this._room != null)
         {
            this._room.ratingHeader = value;
         }
      }

      public function get contactMarkers() : String
      {
         return this._contacts != null ? this._contacts.markersText : "";
      }

      public function set contactMarkers(value:String) : void
      {
         if(this._contacts != null)
         {
            this._contacts.markersText = value;
         }
      }

      public function get settingsTab() : String
      {
         return "";
      }

      // The page of the settings window's unicum.gg tab (src/unicum/settings_tab.py).
      public function set settingsTab(value:String) : void
      {
         SettingsTab.page = value;
      }

      // What the tab's buttons, Apply or OK sent, for Python to take. A call,
      // not a property: the proxy Python holds this view by reads a property
      // once and answers with that value ever after, so anything the tab sent
      // later would pile up unread. The call hands the lines over and leaves
      // none behind.
      public function takeSettingsTabOut() : String
      {
         return SettingsTab.take();
      }

      // The same, as a property, for a client whose proxy cannot call it.
      // Read once by the proxy and answered from its copy ever after, so it
      // is a fallback only.
      public function get settingsTabOut() : String
      {
         return SettingsTab.take();
      }

      public function get roomEnabled() : Boolean
      {
         return this._room == null || this._room.roomEnabled;
      }

      public function set roomEnabled(value:Boolean) : void
      {
         if(this._room != null)
         {
            this._room.roomEnabled = value;
         }
      }

      // Whether this view draws the login screen's account selector, asked
      // for the same reason as takesFlags: Python reloads on save and the
      // view only at the next client start, so a Python half that has the
      // feature must not assume the view beside it does.
      public function takesAccounts() : Boolean
      {
         return true;
      }

      public function set accountLines(value:String) : void
      {
         if(this._accounts != null)
         {
            this._accounts.accountLines = value;
         }
      }

      public function set accountChosen(value:String) : void
      {
         if(this._accounts != null)
         {
            this._accounts.accountChosen = value;
         }
      }

      public function set accountsEnabled(value:Boolean) : void
      {
         if(this._accounts != null)
         {
            this._accounts.accountsEnabled = value;
         }
      }

      public function set accountOther(value:String) : void
      {
         if(this._accounts != null)
         {
            this._accounts.accountOther = value;
         }
      }

      public function set accountPlacement(value:String) : void
      {
         if(this._accounts != null)
         {
            this._accounts.accountPlacement = value;
         }
      }

      public function set accountLabel(value:String) : void
      {
         if(this._accounts != null)
         {
            this._accounts.accountLabel = value;
         }
      }

      // The account the player picked, once. A call and not a property for
      // the same reason as takeSortMode: a property is read once by the
      // proxy and answered from that copy ever after, so a pick would never
      // come back.
      public function takeAccountPick() : String
      {
         return this._accounts != null ? this._accounts.takePick() : "";
      }

      public function takeAccountReport() : String
      {
         return this._accounts != null ? this._accounts.report() : "no account selector";
      }

      // Look for the login form again. Python calls it while the screen is
      // up and nothing has been found; see LoginAccounts.look.
      public function findAccountForm() : void
      {
         if(this._accounts != null)
         {
            this._accounts.look();
         }
      }

      // Whether this view draws the login screen's "Open Game Center" button,
      // asked for the same reason as takesAccounts: Python reloads on save and
      // the view only at the next client start.
      public function takesGameCenter() : Boolean
      {
         return true;
      }

      public function set gameCenterLabel(value:String) : void
      {
         if(this._gameCenter != null)
         {
            this._gameCenter.gameCenterLabel = value;
         }
      }

      public function set gameCenterEnabled(value:Boolean) : void
      {
         if(this._gameCenter != null)
         {
            this._gameCenter.gameCenterEnabled = value;
         }
      }

      public function set gameCenterPlacement(value:String) : void
      {
         if(this._gameCenter != null)
         {
            this._gameCenter.gameCenterPlacement = value;
         }
      }

      public function set gameCenterAccount(value:String) : void
      {
         if(this._gameCenter != null)
         {
            this._gameCenter.gameCenterAccount = value;
         }
      }

      public function set gameCenterTooltip(value:String) : void
      {
         if(this._gameCenter != null)
         {
            this._gameCenter.gameCenterTooltip = value;
         }
      }

      // Whether the player clicked "Open Game Center", once. A call, not a
      // property, for the same reason as takeAccountPick.
      public function takeGameCenterOpen() : String
      {
         return this._gameCenter != null ? this._gameCenter.takeOpen() : "";
      }

      public function takeGameCenterReport() : String
      {
         return this._gameCenter != null ? this._gameCenter.report() : "no Game Center button";
      }

      public function findGameCenterForm() : void
      {
         if(this._gameCenter != null)
         {
            this._gameCenter.look();
         }
      }

      // Whether this view draws the e-mail form's "use the Game Center account"
      // button, asked for the same reason as takesAccounts: Python reloads on
      // save and the view only at the next client start.
      public function takesGcReturn() : Boolean
      {
         return true;
      }

      public function set gcReturnLabel(value:String) : void
      {
         if(this._gcReturn != null)
         {
            this._gcReturn.gcReturnLabel = value;
         }
      }

      public function set gcReturnEnabled(value:Boolean) : void
      {
         if(this._gcReturn != null)
         {
            this._gcReturn.gcReturnEnabled = value;
         }
      }

      public function set gcReturnPlacement(value:String) : void
      {
         if(this._gcReturn != null)
         {
            this._gcReturn.gcReturnPlacement = value;
         }
      }

      public function set gcReturnTooltip(value:String) : void
      {
         if(this._gcReturn != null)
         {
            this._gcReturn.gcReturnTooltip = value;
         }
      }

      // Whether the player clicked "use the Game Center account", once. A call,
      // not a property, for the same reason as takeAccountPick.
      public function takeGcReturnClick() : String
      {
         return this._gcReturn != null ? this._gcReturn.takeClick() : "";
      }

      public function takeGcReturnReport() : String
      {
         return this._gcReturn != null ? this._gcReturn.report() : "no Game Center return button";
      }

      public function findGcReturnForm() : void
      {
         if(this._gcReturn != null)
         {
            this._gcReturn.look();
         }
      }

      override protected function configUI() : void
      {
         super.configUI();
         mouseEnabled = false;
         this._titles = new TitleHtml(this);
         this._room = new RoomTools(this);
         this._contacts = new ContactColumns(this);
         this._settingsTabs = new SettingsTabs(this);
         this._backdrop = new Backdrop();
         this._accounts = new LoginAccounts(this);
         this._gameCenter = new LoginGameCenter(this);
         this._gcReturn = new LoginGcReturn(this);
      }

      override protected function onDispose() : void
      {
         this._titles.dispose();
         this._room.dispose();
         this._contacts.dispose();
         this._settingsTabs.dispose();
         this._backdrop.dispose();
         this._accounts.dispose();
         this._gameCenter.dispose();
         this._gcReturn.dispose();
         super.onDispose();
      }
   }
}
