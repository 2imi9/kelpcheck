"""Feed Studio's own weights the periods in the order Studio trained them on.

Studio's runner built its dataset with rslearn 0.0.27, whose default per_period_mosaic_reverse_time_order=True
stores the three 30-day periods newest first (June, May, April). Our dataset stores them oldest first. With legacy
timestamps a period's position in the stack is its month slot, so Studio's model must get them reversed. Used only by
model_studio.yaml; the runs we train ourselves use our order throughout.
"""
import torch
from rslearn.train.transforms.transform import Transform


class ReverseTime(Transform):
    def __init__(self, selectors: list[str] = ["sentinel2_l2a"]):
        super().__init__()
        self.selectors = selectors

    def apply_image(self, image):
        image.image = torch.flip(image.image, dims=[1])  # C, T, H, W: reverse T
        if image.timestamps is not None:
            image.timestamps = image.timestamps[::-1]
        return image

    def forward(self, input_dict, target_dict):
        self.apply_fn(self.apply_image, input_dict, target_dict, self.selectors)
        return input_dict, target_dict
