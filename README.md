# Hair Guide Mesh

[English](README.en.md) · [Blender アドオン ZIP](https://github.com/khrtz/hair-guide-mesh/releases/download/v0.2.0/hair-guide-mesh-0.2.0-blender.zip) · [編集用 .blend](https://github.com/khrtz/hair-guide-mesh/releases/download/v0.2.0/hair-workshop.blend) · [CI](https://github.com/khrtz/hair-guide-mesh/actions/workflows/ci.yml)

| Iris · 青紫からミント | Ember · 茜から金 |
| --- | --- |
| ![正面の青いボブ](docs/overview.png) | ![同じガイドの暖色パレット](docs/ember.png) |

Blender でカーブを描き、セルルックの毛束を作るアドオンです。サンプルは頭頂、襟足、表面の流れ、顔に沿う房、ほつれ毛を **72本のガイド** に分けています。各ガイドから立体の房を生成し、毛先の色や光の帯をマテリアルで描いています。画像は同梱モデルを EEVEE でレンダリングしたものです。

| 斜め | 横 | 後ろ |
| --- | --- | --- |
| ![斜め](docs/turn.png) | ![横](docs/side.png) | ![後ろ](docs/back.png) |

## 一房だけ変えてみる

1. Blender の **編集 → プリファレンス → アドオン → ディスクからインストール** で上のZIPを選び、有効にします。配布ファイルの生成・検証には Blender 5.1.2 を使用しています。
2. **hair-workshop.blend** を開き、3D画面で `N` → **Hair Guides → 仕上がりを見る**。アドオンなしで絵を確認するには `F12`。
3. **房をクリックして選択** を押し、前髪をクリックします。`Tab` → 毛先の点を選択 → `G` → `X` → `0.04` → `Enter`。もう一度 `Tab` で戻り **Update Selected Guide**。目の上に残る空間を見比べます。
4. 房ごとに **Root / Middle / Tip** で幅を、**太い位置** で最大幅の位置を、**稜線** と **偏り** で断面を調整できます。**Twist** で毛先の向きを変え、再生成します。
5. ガイドを選んだまま **Palette** を Ember に変え、**配色を変更**。同じ親に属する生成済みの房をまとめて切り替えます。自分で割り当てた通常のマテリアルはそのままです。

## 自分のキャラクターに合わせる

- **ボブを作成** で3Dカーソル位置に髪だけを生成。親の **Hair · Transform** を `G` と `S` で頭に合わせます。テンキーの `1` と `3` で額と耳の隙間を確認し、個々のガイドを動かします。頭の形への自動フィットや交差解消はありません。
- 新しい房は **Place Root, Middle, Tip** で根元・中間・先端を順にクリック。点は3Dカーソルを通る表示平面に置かれます。別の角度から奥行きを調整してください。**Add Front Reference** で参考画像を置けます。
- **Make Editable Mesh Copy** で独立したメッシュを作ります。側面は四角面で、UVの切れ目でも頂点を共有します。根元と先端のふたは多角形です。`Tab` → `2` → 横辺を `Alt+左クリック` すると断面を一周できます。元のガイドを再生成すると元のプレビューも戻るため、重複表示に注意してください。

作例はオリジナルの上半身モデルです。顔の線やアクセサリーは正面と斜めの見え方を重視しています。リグと髪の物理演算は含みません。

## Python と再現手順

Python 版はガイド列から弧長で再サンプリングし、断面を運びながら幅とねじれを補間します。OBJ では法線や UV の継ぎ目に頂点を複製し、三角形で出力します。小さな入力例は [guides.json](examples/guides.json)、作例の全ガイドは [styles.py](src/hair_guide_mesh/styles.py) にあります。

```sh
python -m pip install -e ".[test]"
hair-guide-mesh examples/guides.json hair.obj
python -m pytest
blender -b --factory-startup --python-exit-code 1 -P examples/blender_example.py -- build
blender -b --factory-startup build/hair-workshop.blend --python-exit-code 1 -P examples/verify_hair.py
```

[MIT License](LICENSE)
