struct buf {
  int valid;    // has data been read from disk?
  int disk;     // does disk "own" buf?
  int disk_err; // set by the interrupt handler on an I/O error
  uint dev;
  uint blockno;
  struct sleeplock lock;
  uint refcnt;
  struct buf *prev; // LRU cache list
  struct buf *next;
  uchar data[BSIZE];
};
