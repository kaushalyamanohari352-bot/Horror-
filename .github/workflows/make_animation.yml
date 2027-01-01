name: Make video
on:
  workflow_dispatch:
    inputs:
      story:
        description: "Story file name inside the stories folder"
        required: true
        default: "story1.txt"
jobs:
  build:
    runs-on: ubuntu-latest
    timeout-minutes: 60
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
      - run: sudo apt-get update && sudo apt-get install -y ffmpeg imagemagick fonts-noto-core libfribidi0
      - run: pip install -r requirements.txt
      - run: python make_video.py stories/${{ github.event.inputs.story }} output.mp4
        env:
          PIXABAY_API_KEY: ${{ secrets.PIXABAY_API_KEY }}
          GEMINI_API_KEY: ${{ secrets.GEMINI_API_KEY }}
      - uses: actions/upload-artifact@v4
        with:
          name: video
          path: |
            output.mp4
            output.mp4.credits.txt
