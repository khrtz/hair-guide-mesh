# Hair Guide Mesh

[English](README.en.md) · [CI](https://github.com/khrtz/hair-guide-mesh/actions/workflows/ci.yml) · [Releases](https://github.com/khrtz/hair-guide-mesh/releases)

![描き直せるガイドから作った前髪と横髪の3Dモデル](docs/overview.png)

頭に沿って描いた根元・中間・毛先の3点から、前髪や横髪の仮メッシュを作ります。カーブを編集してからプレビューを再生成でき、太さ・厚み・ねじれを別々に調整できます。房をメッシュにして陰影と輪郭を作りたい場面と、薄いヘアカードで軽くしたい場面に対応します。

## 始め方

Blender の **Preferences → Add-ons → Install from Disk** で [アドオン ZIP](https://github.com/khrtz/hair-guide-mesh/releases/download/v0.1.0/hair-guide-mesh-0.1.0-blender.zip) をインストールして有効にします。作例から試すなら [練習用 .blend](https://github.com/khrtz/hair-guide-mesh/releases/download/v0.1.0/hair-workshop.blend) を開いてください。Blender 5.1 で動作確認しています。

Python CLI のインストール

```sh
python -m pip install https://github.com/khrtz/hair-guide-mesh/releases/download/v0.1.0/hair_guide_mesh-0.1.0-py3-none-any.whl
```

1. 3D ビューで **Hair Guides** を開きます。参考絵がある場合は **Add Front Reference**、正面へ切り替えるにはテンキーの `1` を使います。
2. **Place Root, Middle, Tip** を押し、ビュー内で3点を順にクリックします。点は 3D カーソルを通るビュー平面に配置されます。横方向の厚みや奥行きも後から編集できます。
3. カーブを選び `Tab` で編集、`G` で点を動かし、Object Mode に戻って **Update Selected Guide**。根元・中間・毛先の太さは別々に変えられます。
4. 形が決まったら **Make Editable Mesh Copy** で通常の編集できるメッシュを作ります。元のカーブは後から作り直せます。

Python API と CLI からも使えます。JSON の例は [guides.json](examples/guides.json) です。

```sh
hair-guide-mesh examples/guides.json hair.obj
```

## デモとテスト

```sh
python -m pip install -e ".[test]"
python examples/demo.py
python -m pytest
```

[MIT License](LICENSE)
