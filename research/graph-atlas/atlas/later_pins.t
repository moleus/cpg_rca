use strict;
use warnings FATAL => 'all';
use Test::More;
use File::Temp qw(tempfile);
use IPC::Open3;
use Symbol qw(gensym);
use JSON::PP qw(encode_json);
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use ApacheFields qw(load_json);

chdir "$FindBin::Bin/.." or die $!;
my $file='results/next-projects.json';
my $future=load_json($file);
my $table=index_by('results/next-projects.csv','prefix');
is(scalar keys %$future,32);
is_deeply([sort keys %$table],[sort keys %$future]);
is_deeply([sort grep {$table->{$_}{scope} ne 'separate'} keys %$table],[qw(APEXMALHAR BATIK LUCENE XBEAN)]);
for my $k (sort keys %$future) {
    die "$k pin" unless $table->{$k}{repo} eq $future->{$k}[0] && length($table->{$k}{branch})
        && $future->{$k}[1]=~/^[0-9a-f]{40}$/;
}
if (my $w=$ENV{ARCHIVE_INPUTS}) {
    sub screen {
        my ($w,$name)=@_;
        my $err=gensym;
        my $pid=open3(undef,my $out,$err,$^X,'atlas/later_pins.pl',$name,
            "$w/peer-hard-audit.csv","$w/casebook-peer.txt",'eighteenth');
        my @lines=<$out>;
        my $log=join '',<$err>;
        waitpid($pid,0)==$pid or die $!;
        return ($?,\@lines,$log);
    }
    my ($code,$lines,$err)=screen($w,$file);
    is($code,0,$err);
    is_deeply($lines,[map {"$_ @{$future->{$_}}\n"} sort keys %$future]);
    my $prior=load_json('eighteenth.json');
    my ($first)=rows('results/eighteenth-pairs.csv');
    my $id='f'x40;
    for my $bad (['BIGTOP','unused',$id],['UNUSED','bigTOP',$id],map {['UNUSED','unused',$_]}
          ($prior->{BIGTOP}[1],@$first{qw(parent fix)})) {
        my ($key,$repo,$rev)=@$bad;
        my ($h,$tmp)=tempfile(UNLINK=>1);
        print {$h} encode_json({$key=>[$repo,$rev]});
        close $h or die $!;
        my ($status,$output,$reason)=screen($w,$tmp);
        ok($status && !@$output);
        like($reason,qr/later overlap \Q$key $repo\E/);
    }
}
done_testing;
