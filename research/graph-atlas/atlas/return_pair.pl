use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(index_by rows);
use NullableReturn qw(propose);
use ReturnedValue qw(candidates);
use NamedLogs ();

$ENV{GIT_NO_LAZY_FETCH}=1;
my ($root)=@ARGV;
my $k='FLINK-22966';
my $pair=index_by('results/original-pairs.csv','issue')->{$k};
my $base=index_by('whole/results/full-roots/cases.csv','issue')->{$k};
my @p=grep { $_->{issue} eq $k } rows('results/nullable/original-null.tsv');
die "pair" unless @p==2 && $p[0]{file} eq $p[1]{file};
my $trace=['org.apache.flink.runtime.checkpoint','StateAssignmentOperation',$p[0]{sink},$p[0]{line}];
my $git="$root/flink.git";
my @methods=([273,305,$trace->[2],'caller',1,1],
    [519,543,$p[0]{producer},'managed',1,0],[553,577,$p[1]{producer},'raw',1,0]);
print "revision,blob,prior_rule,proposals,nullable,receiver_rank,promoted_rank\n";
for my $version (qw(parent fix)) {
    my $sha=NamedLogs::git($git,'rev-parse',"$pair->{$version}:$p[0]{file}");
    chomp $sha;
    my $text=NamedLogs::git($git,'cat-file','blob',$sha);
    my @old=candidates($text,\@methods,$trace,undef);
    my @new=propose($text,$trace);
    my @flags=grep { $_->[2] ne 'other' } @new;
    die $version unless @new==2 && !@old && @flags==($version eq 'fix'?0:2);
    for my $i (0,1) {
        die "producer" unless $p[$i]{producer} eq $new[$i][0] && $p[$i]{declaration}==$new[$i][1];
    }
    die "snapshot" if $version eq 'parent' && $sha ne $p[0]{blob};
    my @ranks=$version eq 'parent' ? ($base->{receiver_through},scalar @flags) : ('','');
    print join(',',$version,$sha,scalar @old,scalar @new,scalar @flags,@ranks),"\n";
}
