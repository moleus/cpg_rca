package FrameSites;
use strict;
use warnings FATAL => 'all';
use Exporter 'import';
use WrappedFrames qw(body repaired);
use JSON::PP;
use Digest::SHA qw(sha256_hex);
our @EXPORT_OK=qw(sites match_site augment root_hash);
sub sites {
    my ($text)=@_;
    my ($fixed)=repaired(body($text));
    my @out;
    for my $line (split /\R/,$fixed) {
        next unless $line =~ m{^\h*(?:(at)(\h+))?(?:[\w.\$\@/-]+/)?((?:[\w\$]+\.)+)([\w\$]+)\.([\w\$<>]+)(\h*)\(\h*([\w\$]+)\.java:([1-9]\d{0,9})\h*\)\h*$}u;
        my ($at,$sep,$package,$class,$name,$pad,$file,$n)=($1,$2,$3,$4,$5,$6,$7,$8);
        next if $n>=2**31 || $class=~/\$$/;
        next unless $class eq $file || index($class,$file.'$')==0;
        if ($name eq '<init>') {
            $name=(split /\$/,$class)[-1];
            next if $name=~/^\d+$/;
        }
        next if $name =~ /[<>]/;
        $name=$1 if $name=~/^lambda\$([^\$]+)\$/;
        $package=~tr{.}{/};
        my $kind=!$at?'bare':($sep eq ' ' && !length $pad?'tight':'spaced');
        push @out,{path=>$package.$file.'.java',name=>$name,line=>0+$n,kind=>$kind};
    }
    return @out;
}
sub match_site {
    my ($site,$key)=@_;
    my ($path,$lo,$hi,$name)=$key=~m{^(.+\.java):(\d+)-(\d+) (.+)$} or return;
    return unless $site->{name} eq $name && $lo<=$site->{line} && $site->{line}<=$hi;
    return $path =~ m{(?:^|/)\Q$site->{path}\E$};
}
sub root_hash {
    my ($base)=@_;
    my $j=JSON::PP->new->ascii->allow_nonref;
    return sha256_hex('{'.join(', ',map {
        $j->encode($_).': ['.join(', ',map {$j->encode($_)} @{$base->{$_}}).']'
    } sort keys %$base).'}');
}
sub augment {
    my ($base,$points)=@_;
    die "schema" unless join(",",sort keys %$base) eq "anchors,lines,stack";
    my %result;
    for my $field (keys %$base) {
        die "array" unless ref($base->{$field}) eq 'ARRAY';
        $result{$field}=[@{$base->{$field}}];
    }
    my %seen=map {$_=>1} @{$base->{stack}};
    my $last=0;
    for my $p (@$points) {
        my ($id,$i,$kind,$line,$key)=@$p;
        die "site" unless $id=~/^[1-9]\d*$/ && $i=~/^[1-9]\d*$/ && $i>$last &&
            $kind=~/^(tight|spaced|bare)$/ && $line=~/^[1-9]\d*$/ &&
            $key=~m{^.+\.java:(\d+)-(\d+) [^\t\r\n]+$} && $1<=$line && $line<=$2;
        $last=$i;
        push @{$result{stack}},$key unless $seen{$key}++;
    }
    return \%result;
}
1;
