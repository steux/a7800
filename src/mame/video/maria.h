// license:BSD-3-Clause
// copyright-holders:Dan Boris
#ifndef MAME_VIDEO_MARIA_H
#define MAME_VIDEO_MARIA_H

#pragma once

#include <functional>


// ======================> atari_maria_device

class atari_maria_device :  public device_t
{
public:
	// construction/destruction
	atari_maria_device(const machine_config &mconfig, const char *tag, device_t *owner, uint32_t clock);

	static void set_cpu_tag(device_t &device, const char *tag) { downcast<atari_maria_device &>(device).m_cpu_tag = tag; }
	static void set_sc0(device_t &device, bool sc0) { downcast<atari_maria_device &>(device).m_sc0 = sc0; }

	void interrupt(int lines);
	void startdma(int lines);
	void display_visible(int pixelx);

	int m_devmode_flag;
	int m_devmode_dmacolor;
	int m_devmode_dmacolorwidth;

	DECLARE_READ8_MEMBER(read);
	DECLARE_WRITE8_MEMBER(write);

	// SC0 / Maria+ support. On SC0 the register sets at 0x120, 0x220 and 0x320
	// are distinct plane registers when Maria+ is active (shadows otherwise).
	void plane_write(int plane, offs_t offset, uint8_t data);
	bool sc0() const { return m_sc0; }
	bool plus_active() const { return m_sc0 && (m_plus_reg & PLUS_PLUS); }
	uint8_t plus_reg() const { return m_plus_reg; }
	// called by the driver whenever the PLUS register is written
	void set_plus_callback(std::function<void (uint8_t)> cb) { m_plus_cb = cb; }

	enum
	{
		PLUS_POKEY1 = 0x01,
		PLUS_POKEY2 = 0x02,
		PLUS_PLUS   = 0x08,
		PLUS_PPAL   = 0x20
	};

	uint32_t screen_update(screen_device &screen, bitmap_ind16 &bitmap, const rectangle &cliprect);

protected:
	// device-level overrides
	virtual void device_start() override;
	virtual void device_reset() override;

private:

	int m_maria_palette[4 * 32];    // one 32 entries color set per Maria+ plane
	int m_line_ram[2][160];
	int m_active_buffer;
	int m_write_mode;
	unsigned int m_dll;
	unsigned int m_dl;
	int m_holey;
	int m_offset;
	int m_vblank;
	int m_dmaon;
	int m_dpp;
	int m_wsync;
	int m_color_kill;
	int m_cwidth;
	int m_bcntl;
	int m_kangaroo;
	int m_rm;
	int m_nmi;
	unsigned int m_charbase;
	bitmap_ind16 m_bitmap;

	// SC0 / Maria+ state
	bool m_sc0;
	uint8_t m_plus_reg;
	std::function<void (uint8_t)> m_plus_cb;
	unsigned int m_p_dpp[4];        // DPP of each plane (plane 0 mirrors m_dpp)
	unsigned int m_p_charbase[4];
	int m_p_cwidth[4];
	unsigned int m_p_dll[4];
	unsigned int m_p_dl[4];
	int m_p_offset[4];
	int m_p_holey[4];

	void draw_scanline();
	void draw_scanline_plus();
	bool plane_enabled(int plane) const { return plane == 0 || (m_p_dpp[plane] & 0xf000) != 0; }
	void plus_fetch_dll(int plane);
	attotime dma_time(int maria_cycles);
	void register_write(int plane, offs_t offset, uint8_t data);
	int is_holey(unsigned int addr);
	int write_line_ram(int addr, uint8_t offset, int pal);

	const char *m_cpu_tag;
	cpu_device *m_cpu;  // CPU whose space(AS_PROGRAM) serves as DMA source
	screen_device *m_screen;
};


// device type definition
DECLARE_DEVICE_TYPE(ATARI_MARIA, atari_maria_device)


#define MCFG_MARIA_DMACPU(_tag) \
	atari_maria_device::set_cpu_tag(*device, _tag);

#define MCFG_MARIA_SC0() \
	atari_maria_device::set_sc0(*device, true);


#endif // MAME_VIDEO_MARIA_H
