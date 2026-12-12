{
  description = "Spool audio chain catalog tools";
  # Locked to the nixpkgs revision Spool's own flake uses, so spool-chain-check
  # builds against the same Qt that Spool ships.
  inputs.nixpkgs.url = "github:NixOS/nixpkgs/0bb8272318b4ca41bf0edc6224df3e3e3046b70d";
  outputs = { nixpkgs, ... }:
    let
      pkgs = nixpkgs.legacyPackages.x86_64-linux;
    in {
      devShells.x86_64-linux.default = pkgs.mkShell {
        packages = with pkgs; [ cmake ninja qt6.qtbase ffmpeg-headless python3 nodejs git ];
      };
    };
}
