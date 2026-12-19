use strict;
use warnings;
use FindBin;
use lib $FindBin::Bin;
use Digest::SHA qw(sha1_hex);
use IPC::Open2;
use JSON::PP qw(decode_json);
use StreamLayout qw(layouts);

my ($cache,$output)=@ARGV;
die "expected mirror root and proposal TSV\n" unless -d $cache && defined $output;
$ENV{GIT_NO_LAZY_FETCH}=1;
open my $out,'>',$output or die $!;
print $out join("\t",qw(issue wave file copy_line tag writer_line reader_lines copied expected bytes expected_bytes changed_method)),"\n";

sub rows {
    my ($path,$each)=@_;
    open my $h,'<',$path or die "$path $!";
    chomp(my $head=<$h>);
    my @cols=split /,/,$head;
    while (<$h>) {
        chomp;
        my @v=split /,/,$_,-1;
        die "$path line $." unless @cols==@v && !/"/;
        my %r;
        @r{@cols}=@v;
        $each->(\%r);
    }
}
sub span {
    my ($s)=@_;
    my @v=$s=~/^([^\t\r\n]+\.java):(\d+)-(\d+) (.+)$/;
    die $s unless @v;
    return @v;
}
sub blob {
    my ($rd,$wr,$id,$path)=@_;
    die $id unless $id=~/^[0-9a-f]{40}$/;
    print $wr "$id:$path\n" or die $!;
    my $head=<$rd> // die $path;
    my ($sha,$len)=$head=~/^([0-9a-f]{40}) blob (\d+)$/ or die $head;
    my $body='';
    while (length $body<$len) {
        read($rd,$body,$len-length($body),length($body)) or die $sha;
    }
    die $sha unless <$rd> eq "\n" && sha1_hex("blob $len\0".$body) eq $sha;
    return $body;
}
print join(',',qw(issue wave repo frames files proposals matched)),"\n";
for my $wave (qw(original ninth tenth)) {
    my (%cases,%pairs,%frames,%proposals,%gold,%by_repo);
    my $root="whole/results/$wave";
    my $legacy=$wave eq 'original';
    rows("results/$wave-pairs.csv",sub {
        my $r=shift;
        $pairs{$r->{issue}}=$r;
        $cases{$r->{issue}}=$r if $legacy;
    });
    if ($legacy) {
        for my $repo (qw(flink zookeeper)) {
            open my $f,'<',"results/$repo-links.jsonl" or die $!;
            while (<$f>) {
                my $r=decode_json($_);
                my $id=$r->{issue};
                next unless $cases{$id};
                my @obs=@{$r->{stack}};
                splice @obs,10 if @obs>10;
                for my $s (@obs) {
                    my ($file,$lo,$hi)=span($s);
                    $frames{$id}{$file}{$s}=[$lo,$hi];
                }
            }
        }
    } else {
        rows("$root/eligibility.csv",sub {
            my $r=shift;
            $cases{$r->{issue}}=$r if $r->{primary};
        });
        rows("$root/alignment-records.csv",sub {
            my $r=shift;
            return unless $cases{$r->{issue}} && $r->{kind} eq 'stack';
            my ($file,$lo,$hi)=span($r->{projection});
            $frames{$r->{issue}}{$file}{$r->{projection}}=[$lo,$hi];
        });
    }
    for my $id (keys %cases) {
        die $id unless $pairs{$id}{repo} eq $cases{$id}{repo};
        push @{$by_repo{$cases{$id}{repo}}},$id;
    }
    for my $repo (sort keys %by_repo) {
        my $dir=$legacy ? "$cache/$repo.git":"$cache/$wave/$repo.git";
        my $pid=open2(my $rd,my $wr,'git','-C',$dir,'cat-file','--batch');
        for my $id (sort @{$by_repo{$repo}}) {
            for my $file (sort keys %{$frames{$id}}) {
                my $body=blob($rd,$wr,$pairs{$id}{parent},$file);
                my @spans=values %{$frames{$id}{$file}};
                my $n=1+($body=~tr/\n//);
                die "$id $file" if grep {$_->[0]<1 || $_->[1]<$_->[0] || $_->[1]>$n} @spans;
                push @{$proposals{$id}},map {[$file,@$_]} layouts($body,\@spans);
            }
        }
        close $wr;
        close $rd;
        waitpid($pid,0);
        die $repo if $?;
    }
    if ($legacy) {
        for my $repo (qw(flink zookeeper)) {
            open my $f,'<',"results/$repo.jsonl" or die $!;
            while (<$f>) {
                my $r=decode_json($_);
                $gold{$r->{issue}}=$r->{gold} if $cases{$r->{issue}};
            }
        }
    } else {
        rows("$root/elements/target-distances.csv",sub {
            my $r=shift;
            push @{$gold{$r->{issue}}},[span($r->{method})] if $cases{$r->{issue}};
        });
    }
    for my $id (sort keys %cases) {
        die $id unless @{$gold{$id}}==$cases{$id}{gold};
        my ($matched,$n)=(0,0);
        for my $p (@{$proposals{$id}}) {
            my ($file,$line)=@$p;
            my @hit=grep {$_->[0] eq $file && $_->[1]<=$line && $line<=$_->[2]} @{$gold{$id}};
            $matched++ if @hit==1;
            print $out join("\t",$id,$wave,@$p,@hit==1?$hit[0][3]:''),"\n";
        }
        $n+=keys %$_ for values %{$frames{$id}};
        print join(',',$id,$wave,$cases{$id}{repo},$n,scalar(keys %{$frames{$id}}),scalar(@{$proposals{$id}}),$matched),"\n";
    }
}
close $out or die $!;
