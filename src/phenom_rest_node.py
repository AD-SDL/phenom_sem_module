"""REST-based node for the Thermo Fischer Phenom SEM"""

from typing import Annotated, ClassVar, Optional
from pathlib import Path
import time

from madsci.common.types.admin_command_types import AdminCommandResponse
from madsci.common.types.node_types import (
    NodeIntrinsicLocationDefinition,
    NodeRepresentationTemplateDefinition,
    RestNodeConfig,
)
from madsci.common.types.resource_types import (
    DiscreteConsumable,
    Slot,
)
from madsci.node_module.helpers import action
from madsci.node_module.rest_node_module import RestNode

# Phenom imports 
import PyPhenom as ppi


class PhenomNodeConfig(RestNodeConfig):
    """Configuration for the Phenom node."""

    # TODO: Test pulling these from an env

    ip_address: Optional[str] = 'Simulator'
    """IP Address of the Phenom SEM"""
    phenom_id: Optional[str] = 'Simulator'  
    """PhenomID of the Phenom SEM"""
    username: Optional[str] = ''
    """Vendor provided username for the Phenom SEM"""
    password: Optional[str] = ''
    """Vendor provided password for the Phenom SEM"""
    state_update_interval: Optional[float] = 5.0
    """Interval for updating module state in seconds."""


class PhenomNode(RestNode):
    """A node to control the Phenom SEM device."""

    phenom = None
    config_model = PhenomNodeConfig
    config: PhenomNodeConfig = PhenomNodeConfig()
    module_version = "1.1.0"

    # TODO: Add intrinsic location(s)?

    def startup_handler(self) -> None:
        """Called to (re)initialize the node. Should be used to open connections to devices or initialize any other resources."""
        # self.init_resource_templates()
        # self.create_resources()

        # Initialize phenom connection
        self.phenom = ppi.Phenom(
            self.config.ip_address,
            self.config.username,
            self.config.password,
        )
        self.logger.log_info("Phenom SEM connected.")
        time.sleep(1)  # TODO: Is this necessary?

        # Put instrument in operational mode
        # TODO: Do we want to do this here?
        self.phenom.Activate()
        self.logger.log_info("Phenom SEM activated.")


    def init_resource_templates(self) -> None:
        """Initialize resource templates used by this node module."""
        # TODO: Implement
        pass
        

    def create_resources(self) -> None:
        """Create resources used by this node."""
        # TODO: Implement
        pass


    def shutdown_handler(self) -> None:
        """Called to close connections to devices or clean up any other resources."""
        try:
            if self.phenom:
                del self.phenom
                self.phenom = None
        except Exception as err:
            self.logger.log_error(f"Error shutting down the Phenom Node: {err}")

    def state_handler(self) -> None:
        """Periodically checks the state of the Phenom device and updates the node's state."""

        try: 
            if self.phenom:
                instrument_mode = self.phenom.GetInstrumentMode()
                operational_mode = self.phenom.GetOperationalMode()
                sem_viewing_mode = self.phenom.GetSemViewingMode()

                self.node_state = {
                    "instrument_mode": str(instrument_mode),
                    "operational_mode": str(operational_mode),
                    "sem_viewing_mode": str(sem_viewing_mode)
                }
            else:
                self.logger.log_error("Phenom interface is not initialized")
                return

        except Exception as e:
            self.logger.log_error(
                f"Error collecting state information in state handler: {e}."
            )

    
    @action(name="move_to_NavCam")
    def move_to_nav_cam(
        self
    ) -> None:
        """Move sample to NavCam."""
        self.phenom.MoveToNavCam()

    @action(name="take_image_NavCam")
    def take_image_nav_cam(
        self, 
    ) -> Annotated[Path, "NavCam image path"]:
        """Take an image using the NavCam."""
        # TODO: Add move_to_nav_cam into this function?

        image_path = "C:\\Users\\RPL\\workspace\\phenom_sem_module\\src\\NavCam2.tiff"

        acqCamParams = ppi.CamParams()  # create cam parameters
        acqCamParams.size = ppi.Size(912,912) # set image resolution
        acqCamParams.nFrames = 1  # set number of images to acquire
        acqNavCam = self.phenom.NavCamAcquireImage(acqCamParams)  # take image
        ppi.Save(acqNavCam, image_path)  # save the image (can use full path)

        # TODO: Test downloading this file from MADSci dashboard.
        return Path(image_path)

    @action(name="move_to_SEM")
    def move_to_sem(
        self
    ) -> None:
        """Move sample to SEM."""
        self.phenom.MoveToSem()  # move sample to SEM
        time.sleep(7)  # wait for auto contrast and brightness

    

if __name__ == "__main__":
    phenom_node = PhenomNode()
    phenom_node.start_node()
